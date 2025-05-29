from typing import List
from fastapi import APIRouter, HTTPException
from asyncua import Client, ua
from app.core.config import settings
from transpara import tlogging

# Import the new OOP-based manager and models
from app.opcua_client import OpcUaManager
from app.schemas import TestConnectionRequest, ValidateItemsRequest

logger = tlogging.get_logger(__name__)
router = APIRouter()

# FastAPI endpoint to get available items
@router.get("/available-items")
async def available_items():
    try:
        # Create an instance of OpcUaManager using configuration from settings
        manager = OpcUaManager(settings.OPCUA_CONFIG)
        items = await manager.get_available_items()
        return {"items": items}
    except Exception as e:
        logger.error(f"Error fetching available items: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# FastAPI endpoint to validate items and retrieve detailed information
@router.post("/validate-items", summary="Validate Monitored Items")
async def validate_items(request: ValidateItemsRequest):
    """
    Validate a list of OPC UA monitored items and return detailed information.
    
    - If `monitored_items` is not provided, the system will fall back to the default config.
    - Returns a list with node details or an error message if the validation fails.
    """
    try:
        # Use monitored_items from the request if provided, otherwise use settings
        monitored_items = request.monitored_items or settings.OPCUA_CONFIG.get('monitored_items', [])
        if not monitored_items:
            raise HTTPException(status_code=400, detail="No monitored items provided or configured.")
        
        logger.info(f"Monitored items received: {monitored_items}")

        # Create an instance of OpcUaManager and connect a client
        manager = OpcUaManager(settings.OPCUA_CONFIG)
        client = await manager.create_client()
        
        # Retrieve item details using the new manager method
        details = await manager.get_item_details(client, monitored_items)
        
        await client.disconnect()
        return {"status": "success", "items": details}
    except Exception as e:
        logger.terror(f"Error validating items: {str(e)}")
        return {"status": "error", "message": str(e)}


# Test connection to the OPC UA server
@router.post("/test-connection", summary="Test OPC UA Server Connection")
async def test_connection(request: TestConnectionRequest):
    """
    Test connection to the specified OPC UA endpoint.
    
    Args:
        opcua_endpoint_url (str): The URL of the OPC UA server to connect to.
        
    Returns:
        dict: A status message indicating success or failure.
    """
    try:
        # Build a minimal configuration for testing using the provided endpoint URL
        # Load a copy of the current OPC UA configuration
        current_config = settings.OPCUA_CONFIG.copy()

        # Update the configuration with values from the request
        current_config.update({
            "opcua_endpoint_url": str(request.opcua_endpoint_url),
            "user_identity": request.user_identity.model_dump() if request.user_identity else {"auth_method": "Anonymous"},
            "security_mode": str(request.security_mode) if request.security_mode else "None",
            "security_policy": str(request.security_policy) if request.security_policy else "None",
            "connection_timeout_sec": int(request.connection_timeout_sec) if request.connection_timeout_sec is not None else 10
        })

        logger.tdebug(f"Testing connection with config: {current_config}")
        manager = OpcUaManager(current_config)
        client = await manager.create_client()

        # Attempt to connect to the server
        await client.connect()
        
        # Disconnect after successful connection
        await client.disconnect()  # Disconnect after testing
        return {"status": "Connection successful"}
    except Exception as e:
        logger.error(f"Failed to connect to OPC UA server at {request.opcua_endpoint_url}: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to connect to OPC UA server at {request.opcua_endpoint_url}: {str(e)}"
        )


# Example FastAPI health check endpoint
@router.get("/health")
async def health_check():
    return {"status": "OK"}
