import asyncio
from asyncua import Client, ua
from fastapi import HTTPException
from transpara import tlogging
from app.core.config import settings
from typing import List, Dict

logger = tlogging.get_logger(__name__)

# Global OPC UA client to be reused across requests
opcua_client = None

# Convert security mode and policy from string to asyncua enums
def get_security_mode(mode: str):
    return {
        "Invalid": ua.MessageSecurityMode.Invalid,  # Invalid mode
        "None": ua.MessageSecurityMode.None_,  # No security
        "Sign": ua.MessageSecurityMode.Sign,  # Signing but no encryption
        "SignAndEncrypt": ua.MessageSecurityMode.SignAndEncrypt  # Both signing and encryption
    }.get(mode, ua.MessageSecurityMode.None_)  # Fallback to None if mode not found


def get_security_policy(policy: str):
    return {
        "None": ua.SecurityPolicyType.NoSecurity,  
        "Basic128Rsa15_Sign": ua.SecurityPolicyType.Basic128Rsa15_Sign,  
        "Basic128Rsa15_SignAndEncrypt": ua.SecurityPolicyType.Basic128Rsa15_SignAndEncrypt,  
        "Basic256_Sign": ua.SecurityPolicyType.Basic256_Sign,  
        "Basic256_SignAndEncrypt": ua.SecurityPolicyType.Basic256_SignAndEncrypt,  
        "Basic256Sha256_Sign": ua.SecurityPolicyType.Basic256Sha256_Sign, 
        "Basic256Sha256_SignAndEncrypt": ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt,  
    }.get(policy, ua.SecurityPolicyType.NoSecurity)  # Fallback to NoSecurity if policy not found



class SubscriptionHandler:
    """
    The SubscriptionHandler is used to handle the data that is received for the subscription.
    """
    async def datachange_notification(self, node, val, data):
        """
        Callback for asyncua Subscription.
        This method will be called when the Client received a data change message from the Server.
        """
        logger.info(f"Node {node} has new value: {val}")

async def monitor_values(client: Client, node_ids: list):
    """
    Monitors OPC UA node values and logs their changes.
    """
    try:
        async with client:
            logger.info(f"Connected to OPC UA server at {settings.OPCUA_ENDPOINT_URL}")
            
            # Check each node before subscribing
            nodes = []
            for node_id in node_ids:
                node = client.get_node(node_id)
                try:
                    display_name = await node.read_display_name()
                    logger.info(f"Node {node_id} is valid. Display name: {display_name.Text}")
                    nodes.append(node)
                except Exception as e:
                    logger.terror(f"Node {node_id} is invalid or not found. Error: {e}")
            
            # Proceed to subscribe to valid nodes only
            if not nodes:
                logger.error("No valid nodes to monitor.")
                return
            
            subscription = await client.create_subscription(500, SubscriptionHandler())
                   
            for node in nodes:
                logger.info(f"Monitoring node: {node}")
                await subscription.subscribe_data_change(node)
                
            # Keep the subscription alive
            while True:
                await asyncio.sleep(1)
    except Exception as e:
        logger.terror(f"An error occurred while monitoring values: {e}")
    finally:
        if subscription:
            logger.info("Canceling subscription")
            await subscription.delete()

async def start_opcua_client():
    global opcua_client # Mark opcua_client as global to make it accessible across functions

    # Create an OPC UA client and connect to the server
    opcua_client = Client(url=settings.OPCUA_ENDPOINT_URL)

    # Apply security mode and policy
    print(get_security_policy(settings.SECURITY_POLICY))
    print(get_security_mode(settings.SECURITY_MODE))
    # Check if the security policy is not 'None', then certificate and private_key are required
    if settings.SECURITY_POLICY != "None":
        await opcua_client.set_security(
            policy=get_security_policy(settings.SECURITY_POLICY),
            mode=get_security_mode(settings.SECURITY_MODE),
            certificate=settings.CLIENT_CERTIFICATE_PATH,
            private_key=settings.CLIENT_PRIVATE_KEY_PATH
        )
    else:
        # No security mode
        logger.info("No security mode is applied.")
    
    # Configure user identity if necessary
    if settings.USER_IDENTITY_TYPE == "UserName":
        opcua_client.set_user(settings.USER_NAME, settings.USER_PASSWORD)
    
    try:
        await opcua_client.connect()
        logger.info(f"OPC UA client connected to {settings.OPCUA_ENDPOINT_URL}")
        
        # Monitor values for the items defined in settings.MONITORED_ITEMS
        await monitor_values(opcua_client, [item['nodeId'] for item in settings.MONITORED_ITEMS.values()])
    except Exception as e:
        logger.error(f"Failed to connect to OPC UA server: {e}")
        raise HTTPException(status_code=500, detail="Failed to connect to OPC UA server")


    
    # Monitor values for the items defined in settings.MONITORED_ITEMS
    await monitor_values(opcua_client, [item['nodeId'] for item in settings.MONITORED_ITEMS.values()])


async def browse_node(node):
    """
    Recursively browse a node and retrieve its children.
    """
    node_info = {}
    try:
        display_name = await node.read_display_name()
        node_info['name'] = display_name.Text
        node_info['node_id'] = str(node.nodeid)

        # Retrieve children of the current node
        children = await node.get_children()

        if children:
            node_info['children'] = []
            for child in children:
                child_info = await browse_node(child)
                node_info['children'].append(child_info)
    except Exception as e:
        logger.error(f"Error browsing node {node}: {e}")
    
    return node_info

# Function to get available items (browse nodes)
async def get_available_items() -> List[Dict[str, str]]:
    available_items = []
    
    try:
        # Ensure the client is connected
        if not opcua_client:
            raise ConnectionError("OPC UA client is not connected")
        
        root_node = opcua_client.nodes.root
        objects_node = opcua_client.nodes.objects

        # Browse the objects node to get available items
        children = await objects_node.get_children()

        for child in children:
            try:
                display_name = await child.read_display_name()
                node_id = child.nodeid
                available_items.append({
                    "name": display_name.Text,
                    "node_id": str(node_id)
                })
            except Exception as e:
                logger.error(f"Failed to read child node: {child} - {e}")
                continue  # Continue with the next node if one fails
                
    except ConnectionError as ce:
        logger.error(f"Connection error: {ce}")
    except Exception as e:
        logger.error(f"An error occurred while browsing available items: {e}")
    
    return available_items


# Function to get detailed item information from the provided Node IDs with error handling
async def get_item_details():
    item_details = []

    for item in settings.MONITORED_ITEMS.values():
        node_id = item['nodeId']
        try:
            # Ensure the client is connected
            if not opcua_client:
                raise ConnectionError("OPC UA client is not connected")

            # Retrieve the node
            node = opcua_client.get_node(node_id)

            # Retrieve various attributes for each node
            node_id_str = str(node.nodeid)  # Full NodeId string
            namespace_index = node.nodeid.NamespaceIndex
            identifier_type = node.nodeid.NodeIdType.name
            identifier = node.nodeid.Identifier  # Identifier directly
            node_class = str(await node.read_node_class())
            browse_name = str(await node.read_browse_name())
            display_name = str((await node.read_display_name()).Text)

            # Add retrieved attributes to the response
            item_details.append({
                "NodeId": node_id_str,
                "NamespaceIndex": namespace_index,
                "IdentifierType": identifier_type,
                "Identifier": identifier,
                "NodeClass": node_class,
                "BrowseName": browse_name,
                "DisplayName": display_name
            })

        except ua.UaStatusCodeError as ua_err:
            logger.error(f"Error fetching details for NodeId: {node_id}. UA Status Code Error: {ua_err}")
            item_details.append({
                "NodeId": node_id,
                "Error": f"UA Status Code Error: {ua_err}"
            })
        except Exception as e:
            logger.error(f"Error fetching details for NodeId: {node_id}. Error: {e}")
            item_details.append({
                "NodeId": node_id,
                "Error": f"Error: {e}"
            })
    
    return item_details

