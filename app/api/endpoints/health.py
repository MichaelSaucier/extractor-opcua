from fastapi import APIRouter, HTTPException, Depends
from app.core.operation_mode import ConnectionState
from app.state import AppState, get_app_state  
from transpara import tlogging
from app.core.operation_mode import OperationMode, ConnectionState
from app.core.config import settings
logger = tlogging.get_logger(__name__)
router = APIRouter()

# Example FastAPI health check endpoint
@router.get("/health")
async def health_check():
    return {"status": "OK"}

@router.get("/liveness", summary="Liveness Probe")
async def liveness_probe(app_state: AppState = Depends(get_app_state)):
    """
    Liveness probe to check the health of the OPC UA extractor.
    Checks operation mode, OpcUaManager state, and error counts.
    Returns 200 if healthy, 500 if unhealthy.
    """
    try:
        operation_mode = OperationMode(settings.OPERATION_MODE)
        
        # If in CONFIG mode, allow DISCONNECTED state
        if operation_mode == OperationMode.CONFIG:
            return {"status": "healthy", "operation_mode": operation_mode.value}

        # Check if OpcUaManager is initialized
        opcua_manager = app_state.get_opcua_manager()
        if opcua_manager is None:
            logger.error("Liveness probe: OpcUaManager not initialized")
            raise HTTPException(status_code=500, detail="OpcUaManager not initialized")

        # Check connection state
        if opcua_manager.state == ConnectionState.ERROR:
            logger.error("Liveness probe: OpcUaManager in ERROR state")
            raise HTTPException(status_code=500, detail="OpcUaManager in ERROR state")

        # Allow CONNECTING state temporarily (Kubernetes will retry)
        if opcua_manager.state == ConnectionState.CONNECTING:
            logger.warning("Liveness probe: OpcUaManager in CONNECTING state")
            return {"status": "healthy", "operation_mode": operation_mode.value, "connection_state": opcua_manager.state.value}

        # Check if subscriptions are active (optional, for stricter health check)
        if not opcua_manager.subscriptions and operation_mode in (OperationMode.ACTIVE, OperationMode.LOG_ONLY):
            logger.error("Liveness probe: No active subscriptions in ACTIVE or LOG_ONLY mode")
            raise HTTPException(status_code=500, detail="No active subscriptions")

        return {
            "status": "healthy",
            "operation_mode": operation_mode.value,
            "connection_state": opcua_manager.state.value,
            "consecutive_errors": opcua_manager.consecutive_errors
        }
    except Exception as e:
        logger.error(f"Liveness probe failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Liveness probe failed: {str(e)}")