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
        
        # Allow CONFIG mode to bypass checks
        if operation_mode == OperationMode.CONFIG:
            return {"status": "healthy", "operation_mode": operation_mode.value}

        # Check if OpcUaManager is initialized
        opcua_manager = app_state.get_opcua_manager()
        if opcua_manager is None:
            logger.terror("Liveness probe: OpcUaManager not initialized")
            raise HTTPException(status_code=500, detail="OpcUaManager not initialized")

        # Check for ERROR state
        if opcua_manager.state == ConnectionState.ERROR:
            logger.terror("Liveness probe: OpcUaManager in ERROR state")
            raise HTTPException(status_code=500, detail="OpcUaManager in ERROR state")

        # Check monitored items and subscriptions
        monitored_items = settings.OPCUA_CONFIG.get('monitored_items', [])
        has_monitored_items = len(monitored_items) > 0
        has_valid_nodes = len(opcua_manager.valid_node_ids) > 0

        if operation_mode in (OperationMode.ACTIVE, OperationMode.LOG_ONLY):
            if has_monitored_items and has_valid_nodes:
                # Expect subscriptions if there are valid monitored items
                if not opcua_manager.subscriptions:
                    logger.terror("Liveness probe: No active subscriptions despite valid monitored items")
                    raise HTTPException(status_code=500, detail="No active subscriptions despite valid monitored items")
                
            elif not has_monitored_items:
                # No monitored items configured; application is healthy if connected or disconnected cleanly
                logger.tdebug("Liveness probe: No monitored items configured; subscriptions not expected")
            elif not has_valid_nodes:
                # Monitored items exist but none are valid; application is healthy if not in ERROR state
                logger.tdebug("Liveness probe: No valid nodes found; subscriptions not expected")

        # Check error threshold only if not in retry loop
        if (opcua_manager.consecutive_errors >= opcua_manager.reconnect_error_threshold and 
            opcua_manager.state != ConnectionState.CONNECTING):
            logger.error(f"Liveness probe: Too many consecutive errors: {opcua_manager.consecutive_errors}")
            raise HTTPException(status_code=500, detail=f"Too many consecutive errors: {opcua_manager.consecutive_errors}")

        return {
            "status": "healthy",
            "operation_mode": operation_mode.value,
            "connection_state": opcua_manager.state.value,
            "consecutive_errors": opcua_manager.consecutive_errors,
            "data_points_count": opcua_manager.data_points_count,
            "has_monitored_items": has_monitored_items,
            "has_valid_nodes": has_valid_nodes
        }
    except Exception as e:
        logger.error(f"Liveness probe failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Liveness probe failed: {str(e)}")