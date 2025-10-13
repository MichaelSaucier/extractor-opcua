import asyncio
import logging
import signal
from contextlib import asynccontextmanager

import uvicorn

# Application-specific imports
from app.core.config import settings
from app.core.operation_mode import OperationMode
from app.opcua_client import OpcUaManager
from app.state import app_state  # Singleton instance for managing application state
from app.api.main import app  # Import FastAPI app

# Third-party library imports
from transpara import tlogging
from transpara.internal.output_tstore import OutputTStore

# Configure logging
logging.getLogger('asyncua').setLevel(logging.WARNING)
tlogging.set_log_level(settings.LOG_LEVEL)
logger = tlogging.get_logger(__name__)

@asynccontextmanager
async def manage_resources():
    """Context manager to initialize and clean up application resources."""
    logger.info("Initializing application resources...")
    output_tstore = None
    opcua_manager = None
    opcua_task = None
    tstore_task = None
    try:
        output_tstore = OutputTStore(settings)
        opcua_manager = OpcUaManager(settings.OPCUA_CONFIG)

        app_state.set_opcua_manager(opcua_manager)  # Set in AppState

        opcua_task = asyncio.create_task(opcua_manager.start_client(output_tstore))
        if OperationMode(settings.OPERATION_MODE) == OperationMode.ACTIVE:
            tstore_task = asyncio.create_task(output_tstore.send_data_loop())

        yield output_tstore, opcua_manager, opcua_task, tstore_task
    except Exception as e:
        logger.terror(f"Error initializing resources: {e}", exc_info=True)
        raise
    finally:
        logger.info("Shutting down resources...")
        app_state.set_opcua_manager(None)  # Clear on shutdown
        for task in (opcua_task, tstore_task):
            if task:
                task.cancel()
        try:
            await asyncio.wait([t for t in (opcua_task, tstore_task) if t], timeout=5.0)
        except asyncio.TimeoutError:
            logger.terror("Timeout during shutdown")
        
        if opcua_manager:
            await opcua_manager.disconnect()

async def main():
    """Main application loop to manage operation modes and resources."""
    tasks_running = False
    manage_resources_context = None
    previous_mode = None  

    # Initialize config update event
    settings.initialize_event()

    # Set up signal handlers for graceful shutdown
    loop = asyncio.get_running_loop()
    stop = loop.create_future()

    def handle_shutdown(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        if not stop.done():
            stop.set_result(None)

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, handle_shutdown, sig, None)

    # Start Uvicorn server in the same event loop
    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        loop="asyncio"
    )
    server = uvicorn.Server(config)
    uvicorn_task = asyncio.create_task(server.serve())

    try:
        while not stop.done():
            try:
                operation_mode = OperationMode(settings.OPERATION_MODE)
                config_updated = False

                # Check for configuration updates
                try:
                    await asyncio.wait_for(settings.wait_for_config_update(), timeout=1)
                    logger.info("Configuration update detected. Re-evaluating operation mode...")
                    config_updated = True
                except asyncio.TimeoutError:
                    pass

                # Detect mode change
                mode_changed = previous_mode != operation_mode
                previous_mode = operation_mode

                if operation_mode in (OperationMode.ACTIVE, OperationMode.LOG_ONLY):
                    if not tasks_running or config_updated or mode_changed:
                        if tasks_running:
                            logger.info(f"Mode changed to {operation_mode.name} or config updated: Restarting resources.")
                            try:
                                await manage_resources_context.__aexit__(None, None, None)
                            except Exception as e:
                                logger.terror(f"Error shutting down resources: {e}", exc_info=True)
                                # Reset context variables after exit
                                tasks_running = False
                        # Add a big log message for entering a new mode
                        logger.warning(f"=== ENTERING {operation_mode.name} MODE: STARTING RESOURCES ===")
                        
                        manage_resources_context = manage_resources()
                        await manage_resources_context.__aenter__()
                        tasks_running = True
                elif operation_mode == OperationMode.CONFIG and tasks_running:
                    logger.warning(f"=== ENTERING CONFIG MODE: STOPPING RESOURCES ===")
                    await manage_resources_context.__aexit__(None, None, None)                    
                    tasks_running = False
                previous_mode = operation_mode
                await asyncio.sleep(1)  # Prevent CPU overuse
            except ValueError as e:
                logger.terror(f"Invalid operation mode: {settings.OPERATION_MODE}")
                await asyncio.sleep(5)
            except Exception as e:
                logger.terror(f"Error in main loop: {e}", exc_info=True)
                await asyncio.sleep(5)
    except asyncio.CancelledError:
        logger.info("Main loop cancelled.")
    finally:
        if tasks_running and manage_resources_context:
            try:
                await manage_resources_context.__aexit__(None, None, None)
            except Exception as e:
                logger.terror(f"Error during final resource shutdown: {e}", exc_info=True)
        await server.shutdown()
        uvicorn_task.cancel()
        await asyncio.gather(uvicorn_task, return_exceptions=True)
        logger.info("Main loop shutdown complete.")

if __name__ == "__main__":
    try:
        logger.info("Starting the application...")
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.warning("Application interrupted by user.")
    except Exception as e:
        logger.critical(f"Unexpected error: {e}", exc_info=True)
        raise
    finally:
        logger.info("Application shutdown complete.")