import asyncio
from contextlib import asynccontextmanager
import logging
from app.core.config import settings
from app.core.operation_mode import OperationMode
from app.opcua_client import OpcUaManager
from transpara import tlogging
from transpara.internal.output_tstore import OutputTStore

# Configure logging levels
logging.getLogger('asyncua').setLevel(logging.WARNING)
tlogging.set_log_level(settings.LOG_LEVEL)
logger = tlogging.get_logger(__name__)

@asynccontextmanager
async def manage_resources():
    """
    Context manager for managing application resources such as OutputTStore and OPC UA client.
    """
    logger.info("Initializing application resources...")

    # Initialize OutputTStore
    output_tstore = OutputTStore(settings)

    # Create an instance of OpcUaManager using configuration from settings
    opcua_manager = OpcUaManager(settings.OPCUA_CONFIG)

    # Start OPC UA client and OutputTStore loop as background tasks
    opcua_task = asyncio.create_task(opcua_manager.start_client(output_tstore))
    tstore_task = asyncio.create_task(output_tstore.send_data_loop())
    
    try:
        yield  # Application logic runs here
    finally:
        logger.info("Shutting down application resources...")    
        # Cancel and clean up tasks
        opcua_task.cancel()
        tstore_task.cancel()
        await asyncio.gather(opcua_task, tstore_task, return_exceptions=True)
        
        logger.info("Application shutdown completed.")

async def main():
    """
    Entry point for the application, managing its lifecycle.
    """
    try:
        async with manage_resources():
            while True:  # Keep the application running
                await asyncio.sleep(1)  # Prevent CPU overuse
    except asyncio.CancelledError:
        logger.info("Main application loop was cancelled.")
    except Exception as e:
        logger.critical(f"Unexpected error in main application loop: {e}")
        raise

if __name__ == "__main__":
    try:
        logger.info("Starting the application...")
        
        # Validate and retrieve the operation mode
        try:
            operation_mode = OperationMode(settings.OPERATION_MODE)
            logger.info(f"Operation mode set to: {operation_mode.name}")
        except ValueError as e:
            logger.error(f"Invalid operation mode: {settings.OPERATION_MODE}")
            raise ValueError(f"Invalid operation mode: {settings.OPERATION_MODE}") from e

        # Execute based on operation mode
        if operation_mode in (OperationMode.ACTIVE, OperationMode.LOG_ONLY):
            logger.info(f"Running in {operation_mode.name} mode.")
            asyncio.run(main())
        elif operation_mode is OperationMode.CONFIG:
            logger.info(f"Running in {operation_mode.name} mode.")
            logger.tdebug("Extractor is in config mode.")
    except KeyboardInterrupt:
        logger.warning("Application interrupted by user.")
    except Exception as e:
        logger.critical(f"Unexpected error: {e}", exc_info=True)
        raise
    finally:
        logger.info("Application shutdown complete.")

