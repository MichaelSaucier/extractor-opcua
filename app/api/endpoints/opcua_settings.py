import json
from fastapi import APIRouter, HTTPException
from pydantic import ValidationError
from app.core.config import settings
from app.schemas import OpcuaExtractorProperties
from app.core.operation_mode import OperationMode
from transpara.tlogging import get_logger

router = APIRouter()
logger = get_logger(__name__)

@router.put("/settings/update", summary="Update OPC UA Settings Dynamically")
async def update_opcua_settings(new_properties: OpcuaExtractorProperties):
    try:
        # Validate operation_mode
        try:
            OperationMode(new_properties.operation_mode)
        except ValueError as e:
            logger.error(f"Invalid operation_mode: {new_properties.operation_mode}")
            raise HTTPException(status_code=400, detail=f"Invalid operation_mode: {e}")

        # Update basic top-level settings
        settings.OPERATION_MODE = new_properties.operation_mode
        settings.BASE_PATH = new_properties.base_path
        settings.DATASET_NAME = new_properties.dataset_name
        settings.TSTORE_API_URL = new_properties.tstore_api_url
        settings.TSTORE_FLUSH_INTERVAL_SECONDS = new_properties.tstore_flush_interval_seconds
        settings.TSTORE_FLUSH_SIZE = new_properties.tstore_flush_size
        settings.OUTPUT_BATCH_SIZE = new_properties.output_batch_size
        settings.SOURCE_TZ = new_properties.source_tz
        settings.LOG_ENQUEUING = new_properties.log_enqueuing

        # Update nested OPCUA configuration
        settings.OPCUA_CONFIG = new_properties.opcua_config.model_dump(
            mode='json',
            exclude_none=True,    # drop any field whose value is None
            exclude_unset=True    # also drop any field never provided in the payload
        )
        #logger.tdebug(f"Serialized OPCUA_CONFIG: {json.dumps(settings.OPCUA_CONFIG, indent=2)}")

        # Signal config update
        settings.initialize_event()  # Ensure event is in correct loop
        settings._config_update_event.set()

        logger.info(f"Settings updated in-memory: OPERATION_MODE={settings.OPERATION_MODE}")

        return {"status": "success", "settings": settings.OPCUA_CONFIG}
    
    except ValidationError as e:
        # Handle Pydantic validation errors
        error_details = [
            {
                "field": err["loc"][0] if err["loc"] else "unknown",
                "error": err["msg"],
                "input": err.get("input", "N/A")
            }
            for err in e.errors()
        ]
        logger.error(f"Validation error in update_opcua_settings: {error_details}")
        raise HTTPException(
            status_code=422,
            detail={
                "error": "Validation failed",
                "details": error_details
            }
        )
    except ValueError as e:
        # Handle operation_mode or other ValueErrors
        logger.error(f"Value error in update_opcua_settings: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(e)}")
    except Exception as e:
        logger.error(f"Failed to update OPCUA settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))