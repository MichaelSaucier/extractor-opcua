# Standard library imports
import asyncio
import base64
from pprint import pformat

# Third-party library imports
from asyncua import Client, ua

# Local application imports
from app.core.config import settings
from transpara import tlogging
from transpara.internal.output_tstore import OutputTStore

# Typing imports
from typing import List, Dict

from app.models import MonitoredItem
import logging
# Configure logging levels
logging.getLogger('asyncua').setLevel(logging.WARNING)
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


async def connect_with_retries(client: Client, retries=3, delay=5):
    """Attempt to connect with retry logic on failure"""
    for attempt in range(retries):
        try:
            await client.connect()
            return True  # Return on success
        except ConnectionError as e:
            logger.error(f"Connection failed: {e}. Retrying {attempt + 1}/{retries} in {delay} seconds.")
            await asyncio.sleep(delay)
    raise RuntimeError("Max retries exceeded. Failed to connect to OPC UA server.")


class SubscriptionHandler:
    """
    The SubscriptionHandler is used to handle the data that is received for the subscription.
    https://github.com/FreeOpcUa/opcua-asyncio/blob/master/asyncua/client/client.py#L732
    """
    # We need to pass output_tstore to the SubscriptionHandler class so that it can be used inside the datachange_notification() function
    def __init__(self, output_tstore: OutputTStore, server_name: str):
        self.output_tstore = output_tstore
        self.server_name = server_name
    
    async def datachange_notification(self, node, val, data):
        """
        Callback for asyncua Subscription.
        This method will be called when the Client received a data change message from the Server.
        """
        
        #logger.info(f"Node {node} has new value: {val}")
        
        # Retrieve various attributes for each node
        node_id_str = str(node)  # Full NodeId string
        namespace_index = node.nodeid.NamespaceIndex
        identifier_type = node.nodeid.NodeIdType.name
        identifier = node.nodeid.Identifier  # Identifier directly
        node_class = str((await node.read_node_class()).name)
        browse_name = str((await node.read_browse_name()).Name)
        display_name = str((await node.read_display_name()).Text)

        # Create a dictionary of tags using the retrieved attributes
        tags = {
            "NodeId": node_id_str,
            "NamespaceIndex": namespace_index,
            "IdentifierType": identifier_type,
            "Identifier": identifier,
            "NodeClass": node_class,
            "BrowseName": browse_name,
            "DisplayName": display_name,
            "Server": self.server_name
        }
        #print(node_id_str)
        # Join the tags into a string with key=value pairs separated by commas
        tags_str = ",".join([f"{k}={v}" for k, v in tags.items()])
        
        # Extracting timestamps from the data
        source_timestamp = data.monitored_item.Value.SourceTimestamp
        #server_timestamp = data.ServerTimestamp  

        # Enqueue the data into OutputTStore
        await self.output_tstore.enqueue_data(
            metric=display_name,  # You can customize the metric name here
            value=val,  # The value from the data change
            timestamp=source_timestamp,
            labels=tags_str,
            pytz=None  # Assuming no timezone handling is required
        )
        

async def monitor_values(client: Client, node_ids: list, output_tstore:OutputTStore, server_name: str):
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
                logger.terror("No valid nodes to monitor.")
                return
            
            subscription = await client.create_subscription(500, SubscriptionHandler(output_tstore, server_name))
                   
            for node in nodes:
                logger.info(f"Monitoring node: {node}")
                await subscription.subscribe_data_change(node)
                await asyncio.sleep(0.1)
            # Keep the subscription alive
            while True:
                await asyncio.sleep(1)
    except Exception as e:
        logger.terror(f"An error occurred while monitoring values: {e}")
    finally:
        if subscription:
            logger.info("Canceling subscription")
            await subscription.delete()

async def get_server_application_name(client: Client) -> str:
    """
    Retrieves the Application Name of the OPC UA server from its Endpoint Description.
    """
    try:
        # Get the list of available endpoints
        endpoints = await client.connect_and_get_server_endpoints()
        
        # Extract the ApplicationName from the first endpoint description
        if endpoints and endpoints[0].Server.ApplicationName:
            return endpoints[0].Server.ApplicationName.Text
        else:
            return "Unknown Server"
    
    except Exception as e:
        logger.error(f"Error fetching server application name: {e}")
        return "Unknown Server"

async def create_opcua_client(config: dict) -> Client:
    """
    Creates and returns a configured OPC UA client.
    
    Args:
        config (dict): The OPC UA configuration dictionary.

    Returns:
        Client: A configured and connected OPC UA client instance.
    """
    opcua_endpoint_url = config.get('opcua_endpoint_url', 'opc.tcp://localhost:4840')
    user_identity = config.get('user_identity', {'type': 'Anonymous'})
    security_mode = config.get('security_mode', 'None')
    security_policy = config.get('security_policy', 'None')

    try:
        # Create OPC UA client
        client = Client(url=opcua_endpoint_url)

        logger.info(f"Setting up OPC UA Client with endpoint: {opcua_endpoint_url}")

        # Handle user identity
        user_token_type = user_identity.get('type', 'Anonymous')
        if user_token_type == "UserName":
            # UserName case
            username = user_identity.get('user_name', '')
            password = user_identity.get('password', '')
            client.set_user(username, password)
            logger.info(f"Using UserName: {username}")
        elif user_token_type == "Certificate":
            # Certificate case
            certificate_pem = user_identity.get('certificateDataPemString', '')
            private_key = user_identity.get('privateKey', '')
            if certificate_pem and private_key:
                # Assuming the certificate PEM is already in PEM format, otherwise you might need to convert it.
                certificate_der = base64.b64decode(certificate_pem)  # Convert PEM to DER (if necessary)
                client.set_security_string(
                    private_key=private_key,
                    certificate=certificate_der
                )
                logger.info("Using Certificate for authentication")
            else:
                logger.error("Certificate or private key not provided.")
                raise RuntimeError("Missing certificate or private key for Certificate-based authentication")
        elif user_token_type == "Anonymous":
            # Anonymous case, no further action required
            logger.info("Using Anonymous authentication")
        else:
            logger.error(f"Unsupported user identity type: {user_token_type}")
            raise ValueError(f"Unsupported user identity type: {user_token_type}")

        # Apply security mode and policy
        # Check if the security policy is not 'None', then certificate and private_key are required
        if security_policy != "None":
            await client.set_security(
                policy=get_security_policy(security_policy),
                mode=get_security_mode(security_mode),
                certificate=user_identity.get('certificateDataPemString'),
                private_key=user_identity.get('privateKey')
            )
        else: 
            logger.info("No security mode is applied.")

        logger.info(f"""
            ================= OPC UA Configuration =================
            OPCUA Endpoint URL:     {opcua_endpoint_url}
            Security Mode:          {security_mode}
            Security Policy:        {security_policy}
            User Identity Type:     {user_identity.get('type')}
            Username:               {user_identity.get('user_name', 'None (Anonymous)')}
            Client Certificate:     {user_identity.get('certificateDataPemString', 'None')}
            Private Key Path:       {user_identity.get('privateKey', 'None')}
            =========================================================
        """)

        # Connect to client with retries
        await connect_with_retries(client)
        logger.info(f"Successfully connected to OPC UA server at {opcua_endpoint_url}")

        return client
    except ConnectionError as ce:
        logger.terror(f"Connection error: {ce}")
        raise RuntimeError("Failed to connect to OPC UA server: ConnectionError") from ce
    except Exception as e:
        logger.terror(f"Failed to create and connect OPC UA client: {e}")
        raise RuntimeError("Failed to create OPC UA client") from e


async def start_opcua_client(output_tstore:OutputTStore):
    """
    Starts the OPC UA client and monitors the values of configured nodes.
    
    Args:
        output_tstore (OutputTStore): Instance to handle data storage.
    """
    global opcua_client # Mark opcua_client as global to make it accessible across functions
    try:
        # Access the configuration from settings
        config = settings.OPCUA_CONFIG
        if not config:
            raise RuntimeError("OPC UA configuration is not loaded or is invalid.")
        
        # Retrieve monitored items and validate
        monitored_items = config.get('monitored_items', [])
        if not monitored_items:
            logger.terror("No monitored items found. Skipping monitoring.")
            return
        
        node_ids = [item['node_id'] for item in monitored_items]

        logger.info(f"""
            ================= OPC UA  Monitored Items ===============
            {pformat(monitored_items)}
            =========================================================
        """)

        # Monitoring parameters
        monitoring_params = config.get('monitoring_parameters', {})
        subscription_params = config.get('subscription_parameters', {})
        sampling_interval = monitoring_params.get('sampling_interval', 200)
        queue_size = monitoring_params.get('queue_size', 25)
        publishing_interval = subscription_params.get('publishing_interval', 100)

        logger.info(f"Monitoring parameters: Sampling Interval={sampling_interval}, Queue Size={queue_size}")
        logger.info(f"Subscription parameters: Publishing Interval={publishing_interval}")

        # Create and connect the OPC UA client
        opcua_client = await create_opcua_client(config)

        # Fetch and log the server name
        server_name = await get_server_application_name(opcua_client)
        logger.info(f"Connected to OPC UA Server: {server_name}")

        # Monitor values for the items defined in monitored_items
        await monitor_values(
                opcua_client, 
                node_ids, 
                output_tstore,
                server_name
            )

    except asyncio.CancelledError:
        logger.terror("OPC UA client task was cancelled.")
        raise
    except ConnectionError as ce:
        logger.terror(f"Connection error: {ce}")
        raise RuntimeError("Failed to connect to OPC UA server: ConnectionError") from ce
    except Exception as e:
        logger.terror(f"Failed to connect to OPC UA server: {e}")
        raise RuntimeError("Failed to connect to OPC UA server") from e
    finally:
        if opcua_client and opcua_client.uaclient._uasocket is not None:  # Ensure the client was successfully created
            try:
                await opcua_client.disconnect()
                logger.info("Client disconnected.")
            except Exception as e:
                logger.terror(f"Error during client disconnection: {e}")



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
async def get_item_details(temp_client: Client = None, monitored_items: List[MonitoredItem] = None):
    """
    Retrieve detailed information for monitored items.

    Args:
        temp_client (Client): An optional temporary OPC UA client. If provided, it will be used.
                              Otherwise, the global client (`opcua_client`) will be used.

    Returns:
        list: A list of dictionaries containing details for each monitored item.
    """
    item_details = []

    # Retrieve monitored items from settings
    monitored_items = settings.OPCUA_CONFIG.get('monitored_items', [])
    if not monitored_items:
        logger.warning("No monitored items found in the configuration.")
        return item_details

    # Use the temporary client if provided; otherwise, fall back to the global client
    client = temp_client if temp_client else opcua_client
    if not client:
        raise ConnectionError("No OPC UA client is available. Please provide a temporary client or start the global client.")

    for item in monitored_items:
        node_id = item['node_id']
        if not node_id:
            logger.error(f"Missing 'node_id' in monitored item: {item}")
            continue

        try:
            # Retrieve the node
            node = client.get_node(node_id)

            # Retrieve various attributes for each node
            node_id_str = str(node)  # Full NodeId string
            namespace_index = node.nodeid.NamespaceIndex
            identifier_type = node.nodeid.NodeIdType.name
            identifier = node.nodeid.Identifier  # Identifier directly
            node_class = str((await node.read_node_class()).name)
            browse_name = str((await node.read_browse_name()).Name)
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