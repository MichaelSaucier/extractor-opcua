import asyncio
from asyncua import Client, ua
from fastapi import FastAPI, APIRouter, HTTPException
from app.core.config import settings
from app.opcua_client import start_opcua_client, get_available_items, get_item_details
from transpara import tlogging
from transpara.internal.output_tstore import OutputTStore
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
    # Initialize OutputTStore
    logger.info("Initializing OutputTStore...")
    output_tstore = OutputTStore(settings)
    
    # Startup: Starting the OPC UA client
    logger.info("Starting OPC UA client in startup lifespan...")
    opcua_task = asyncio.create_task(start_opcua_client(output_tstore))
    
    # Start OutputTStore send data loop
    tstore_task = asyncio.create_task(output_tstore.send_data_loop())
    
    try:
        yield
    finally:
        # Cancel tasks on shutdown
        logger.info("Shutting down the application, canceling tasks...")

        opcua_task.cancel()  # Cancel the OPC UA client task
        await opcua_task  # Ensure it finishes or cancels cleanly
        
        tstore_task.cancel()  # Cancel the OutputTStore send data loop
        await tstore_task  # Ensure it finishes or cancels cleanly

        logger.info("Application shut down completed.")

root_router = APIRouter()

# FastAPI app instance
app = FastAPI(
        title="Transpara OPC UA Extractor", 
        lifespan=lifespan
    )

# FastAPI endpoint to get available items
@root_router.get("/available-items")
async def available_items():
    items = await get_available_items()
    return {"items": items}

# FastAPI endpoint to validate items and retrieve detailed information
@root_router.get("/validate-items")
async def validate_items():
    try:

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