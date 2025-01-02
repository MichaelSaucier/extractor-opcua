from typing import List
from fastapi import APIRouter, HTTPException
from asyncua import Client, ua
from app.core.config import settings
from transpara import tlogging

from app.opcua_client import create_opcua_client, get_available_items, get_item_details
from app.models import MonitoredItem, ValidateItemsRequest

logger = tlogging.get_logger(__name__)

router = APIRouter()

# FastAPI endpoint to get available items
@router.get("/available-items")
async def available_items():
    items = await get_available_items()
    return {"items": items}


# FastAPI endpoint to validate items and retrieve detailed information
@router.post("/validate-items")
async def validate_items(request: ValidateItemsRequest):
    try:
        # Use monitored_items from the request if provided, otherwise use settings
        monitored_items = request.monitored_items or settings.OPCUA_CONFIG.get('monitored_items', [])

        if not monitored_items:
            raise HTTPException(status_code=400, detail="No monitored items provided or configured.")

        # Log or process monitored_items as needed
        logger.info(f"Monitored items received: {monitored_items}")

        # Access the configuration from settings
        config = settings.OPCUA_CONFIG
        # Create and connect the OPC UA client
        opcua_client = await create_opcua_client(config)
        # Use get_item_details and pass the monitored items dynamically
        details = await get_item_details(opcua_client, monitored_items)

        opcua_client.disconnect()

        return {"status": "success", "items": details}
    except Exception as e:
        logger.terror(f"Error validating items: {str(e)}")
        return {"status": "error", "message": str(e)}

# Test connection to the OPC UA server
@router.get("/test-connection")
async def test_connection(opcua_endpoint_url: str):
    """
    Test connection to the specified OPC UA endpoint.
    
    Args:
        opcua_endpoint_url (str): The URL of the OPC UA server to connect to.

    Returns:
        dict: A status message indicating success or failure.
    """
    try:
        # Create a client using the provided endpoint URL
        test_client = Client(url=opcua_endpoint_url)
        await test_client.connect()  # Attempt to connect
        await test_client.disconnect()  # Disconnect after testing
        return {"status": "Connection successful"}
    except Exception as e:
        logger.error(f"Failed to connect to OPC UA server at {opcua_endpoint_url}: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to connect to OPC UA server at {opcua_endpoint_url}: {str(e)}"
        )


# Example FastAPI health check endpoint
@router.get("/health")
async def health_check():
    return {"status": "OK"}
