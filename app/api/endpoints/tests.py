# Standard library imports
from typing import List

# Third-party library imports
from fastapi import APIRouter, HTTPException, status
from asyncua import Client, ua
from pydantic import ValidationError

# Local application imports
from app.core.config import settings
from app.opcua_client import OpcUaManager
from app.schemas import TestConnectionRequest, ValidateItemsRequest
from transpara import tlogging

# Initialize logger
logger = tlogging.get_logger(__name__)

# Initialize FastAPI router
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
        # Extract monitored items
        monitored_items = request.model_dump()["monitored_items"] or settings.OPCUA_CONFIG.get("monitored_items", [])
        logger.tdebug(f"Validating {len(monitored_items)} monitored items: {monitored_items}")

        # Validate monitored items
        if not monitored_items:
            logger.warning("No monitored items provided or configured")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No monitored items provided or configured"
            )

        # Create an instance of OpcUaManager and connect a client
        manager = OpcUaManager(settings.OPCUA_CONFIG)
        client = None
        try:
            client = await manager.create_client()
            await client.connect()
            details = await manager.get_item_details(client, monitored_items)
            logger.info(f"Successfully validated {len(details)} items")
            return {"status": "success", "items": details}
        finally:
            if client:
                try:
                    await client.disconnect()
                    logger.tdebug("OPC UA client disconnected")
                except Exception as e:
                    logger.terror(f"Error disconnecting from OPC UA client: {e}")

    except ua.UaStatusCodeError as ua_err:
        logger.terror(f"OPC UA error validating items: {ua_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(ua_err)
        )
    except Exception as e:
        logger.terror(f"Error validating items: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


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
    client = None
    try:
        # Prepare OPC UA config with fallbacks
        current_config = settings.OPCUA_CONFIG.copy()
        current_config.update({
            "opcua_endpoint_url": str(request.opcua_endpoint_url),
            "user_identity": request.user_identity.model_dump() if request.user_identity else {"auth_method": "Anonymous"},
            "security_mode": str(request.security_mode) if request.security_mode else "None",
            "security_policy": str(request.security_policy) if request.security_policy else "None",
            "connection_timeout_sec": int(request.connection_timeout_sec) if request.connection_timeout_sec is not None else 10
        })

        logger.tdebug(f"Testing OPC UA connection with config: {current_config}")

        manager = OpcUaManager(current_config)
        client = await manager.create_client()
        await client.connect()
        logger.info(f"Successfully connected to OPC UA server at {request.opcua_endpoint_url}")
        return {"status": "success", "message": "Connection successful"}
    except ua.UaStatusCodeError as ua_err:
        logger.terror(f"OPC UA status error during test connection: {ua_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(ua_err)
        )
    except Exception as e:
        logger.terror(f"Failed to connect to OPC UA server at {request.opcua_endpoint_url}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
    finally:
        if client:
            try:
                await client.disconnect()
                logger.tdebug("OPC UA client disconnected after test")
            except Exception as disconnect_err:
                logger.terror(f"Error disconnecting OPC UA client during test: {disconnect_err}")
