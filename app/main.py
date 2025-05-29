import asyncio
import signal
from contextlib import asynccontextmanager
import logging
import uvicorn
from app.core.config import settings
from app.core.operation_mode import OperationMode
from app.opcua_client import OpcUaManager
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

        opcua_task = asyncio.create_task(opcua_manager.start_client(output_tstore))
        if OperationMode(settings.OPERATION_MODE) == OperationMode.ACTIVE:
            tstore_task = asyncio.create_task(output_tstore.send_data_loop())

        yield output_tstore, opcua_manager, opcua_task, tstore_task
    except Exception as e:
        logger.error(f"Error initializing resources: {e}", exc_info=True)
        raise
    finally:
        logger.info("Shutting down application resources...")
        shutdown_timeout = 5.0  # seconds
        
        # Cancel tasks with timeout
        if opcua_task:
            opcua_task.cancel()
        if tstore_task:
            tstore_task.cancel()
        
        try:
            await asyncio.wait_for(
                asyncio.gather(
                    opcua_task, 
                    tstore_task, 
                    return_exceptions=True
                ),
                timeout=shutdown_timeout
            )
        except asyncio.TimeoutError:
            logger.error("Timeout during resource shutdown")
        
        # Disconnect OPC UA client
        if opcua_manager:
            try:
                await opcua_manager.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting OpcUaManager: {e}", exc_info=True)
        
        logger.info("Application shutdown completed.")

async def main():
    """Main application loop to manage operation modes and resources."""
    tasks_running = False
    manage_resources_context = None
    output_tstore = None
    opcua_manager = None
    opcua_task = None
    tstore_task = None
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
        "app.api.main:app",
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
                    await asyncio.wait_for(settings.wait_for_config_update(), timeout=0.1)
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
                                logger.error(f"Error shutting down resources: {e}", exc_info=True)
                                logger.error(f"Error shutting down resources: {e}", exc_info=True)
                                # Reset context variables after exit
                                output_tstore = None
                                opcua_manager = None
                                opcua_task = None
                                tstore_task = None
                                tasks_running = False
                        logger.info(f"Entering {operation_mode.name} mode: Starting resources.")
                        try:
                            manage_resources_context = manage_resources()
                            output_tstore, opcua_manager, opcua_task, tstore_task = await manage_resources_context.__aenter__()
                            tasks_running = True
                        except Exception as e:
                            logger.error(f"Failed to start resources in {operation_mode.name} mode: {e}", exc_info=True)
                            await asyncio.sleep(5)  # Retry after delay
                            continue
                elif operation_mode == OperationMode.CONFIG:
                    if tasks_running:
                        logger.info("Entering CONFIG mode: Stopping resources.")
                        try:
                            await manage_resources_context.__aexit__(None, None, None)
                        except Exception as e:
                            logger.error(f"Error shutting down resources: {e}", exc_info=True)
                        tasks_running = False
                        output_tstore = None
                        opcua_manager = None
                        opcua_task = None
                        tstore_task = None

                await asyncio.sleep(1)  # Prevent CPU overuse
            except ValueError as e:
                logger.error(f"Invalid operation mode: {settings.OPERATION_MODE}")
                await asyncio.sleep(5)
            except Exception as e:
                logger.error(f"Error in main loop: {e}", exc_info=True)
                await asyncio.sleep(5)
    except asyncio.CancelledError:
        logger.info("Main loop cancelled.")
    finally:
        if tasks_running and manage_resources_context:
            try:
                await manage_resources_context.__aexit__(None, None, None)
            except Exception as e:
                logger.error(f"Error during final resource shutdown: {e}", exc_info=True)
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