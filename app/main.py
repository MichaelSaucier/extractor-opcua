import asyncio
from asyncua import Client
from fastapi import FastAPI
from app.core.config import settings
from transpara import tlogging
from contextlib import asynccontextmanager
import logging

# Set the log level for asyncua to WARNING
logging.getLogger('asyncua').setLevel(logging.WARNING)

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


# FastAPI app instance
app = FastAPI(lifespan=lifespan)

# OPC UA Server URL
url = "opc.tcp://192.168.1.5:53530/OPCUA/SimulationServer"

# Monitored items (Node IDs)
monitored_items = [
    "ns=3;i=1003",  # Example Node IDs - replace with actual IDs
    "ns=3;i=1005"
]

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
    # Create an OPC UA client and connect to the server
    async with Client(url=url) as client:
        await monitor_values(client, monitored_items)


# Example FastAPI health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "OK"}
