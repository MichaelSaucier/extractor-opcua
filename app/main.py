import asyncio
from asyncua import Client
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



# OPC UA Server URL
url = "opc.tcp://192.168.1.5:53530/OPCUA/SimulationServer"

# Monitored items (Node IDs)
monitored_items = [
    "ns=3;i=1003",  # Example Node IDs - replace with actual IDs
    "ns=3;i=1005"
]

# Global OPC UA client to be reused across requests
opcua_client = None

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
            logger.info(f"Connected to OPC UA server at {url}")
            nodes = [client.get_node(node_id) for node_id in node_ids]
            subscription = await client.create_subscription(500, DataChangeHandler())
            for node in nodes:
                logger.info(f"Monitoring node: {node}")
                await subscription.subscribe_data_change(node)

            while True:
                await asyncio.sleep(1)
    except Exception as e:
        logger.error(f"An error occurred: {e}")
    finally:
        logger.info("Canceling subscription")
        await subscription.delete()

async def start_opcua_client():
    global opcua_client
    # Create an OPC UA client and connect to the server
    opcua_client = Client(url=url)
    await opcua_client.connect()
    logger.info(f"OPC UA client connected to {url}")
    await monitor_values(opcua_client, monitored_items)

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
    
    for node_id in monitored_items:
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
        test_client = Client(url=url)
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