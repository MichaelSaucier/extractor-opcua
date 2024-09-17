import asyncio
from asyncua import Client, ua
from fastapi import FastAPI, APIRouter, HTTPException
from app.core.config import settings
from transpara import tlogging
from contextlib import asynccontextmanager
import logging
from fastapi.middleware.cors import CORSMiddleware

# Set the log level for asyncua to WARNING
logging.getLogger('asyncua').setLevel(logging.WARNING)

# Set the log Level for this app
tlogging.set_log_level(settings.LOG_LEVEL)
logger = tlogging.get_logger(__name__)


# FastAPI startup event to trigger the OPC UA client when the app starts
# Using async lifespan for managing startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Starting the OPC UA client
    logger.info("Starting OPC UA client in startup lifespan...")
    task = asyncio.create_task(start_opcua_client())
    yield
    # Shutdown: Optionally handle any cleanup here if needed
    logger.info("Application is shutting down.")
    task.cancel()
    await task

root_router = APIRouter()

# FastAPI app instance
app = FastAPI(
        title="Transpara OPC UA Extractor", 
        lifespan=lifespan
    )



# # OPC UA Server URL
# endpoint_url = "opc.tcp://192.168.1.5:53530/OPCUA/SimulationServer"

# # Monitored items (Node IDs)
# monitored_items = [
#     "ns=3;i=1003",  # Example Node IDs - replace with actual IDs
#     "ns=3;i=1005"
# ]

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



class DataChangeHandler:
    """
    Handles data change notifications from the OPC UA server.
    """
    async def datachange_notification(self, node, val, data):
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
            
            subscription = await client.create_subscription(500, DataChangeHandler())
                   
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
    global opcua_client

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

# Function to get available items (browse nodes)
async def get_available_items():
    available_items = []
    root_node = opcua_client.nodes.root

    # Browse the objects node to get available items
    objects_node = opcua_client.nodes.objects
    children = await objects_node.get_children()

    for child in children:
        display_name = await child.read_display_name()
        node_id = child.nodeid
        available_items.append({"name": display_name.Text, "node_id": str(node_id)})

    return available_items


# Function to get detailed item information from the provided Node IDs
async def get_item_details():
    item_details = []
    
    for node_id in [item['nodeId'] for item in settings.MONITORED_ITEMS.values()]:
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
    
    return item_details





# FastAPI endpoint to get available items
@root_router.get("/available-items")
async def available_items():
    items = await get_available_items()
    return {"items": items}

# FastAPI endpoint to validate items and retrieve detailed information
@root_router.get("/validate-items")
async def validate_items():
    try:
        if not opcua_client:
            raise Exception("OPC UA client not connected")

        # Fetch detailed information about the items
        details = await get_item_details()

        return {"status": "success", "items": details}
    except Exception as e:
        logger.terror(f"Error validating items: {str(e)}")
        return {"status": "error", "message": str(e)}


# Test connection to the OPC UA server
@root_router.get("/test-connection")
async def test_connection():
    try:
        test_client = Client(url=settings.OPCUA_ENDPOINT_URL)
        await test_client.connect()
        await test_client.disconnect()  # Close the connection once tested
        return {"status": "Connection successful"}
    except Exception as e:
        logger.error(f"Failed to connect to OPC UA server: {e}")
        raise HTTPException(status_code=500, detail="Failed to connect to OPC UA server")


# Example FastAPI health check endpoint
@root_router.get("/health")
async def health_check():
    return {"status": "OK"}


# Include the router in the FastAPI app
app.include_router(root_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)