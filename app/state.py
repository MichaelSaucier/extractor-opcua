# app/state.py
from typing import Optional
from fastapi import Depends
from app.opcua_client import OpcUaManager
from transpara import tlogging

logger = tlogging.get_logger(__name__)

class AppState:
    """Manages the application's runtime state, including OpcUaManager."""
    def __init__(self):
        self._opcua_manager: Optional[OpcUaManager] = None

    def set_opcua_manager(self, manager: Optional[OpcUaManager]):
        """Set or clear the OpcUaManager instance."""
        self._opcua_manager = manager
        logger.tdebug(f"AppState: Set OpcUaManager to {manager}")

    def get_opcua_manager(self) -> Optional[OpcUaManager]:
        """Get the current OpcUaManager instance."""
        return self._opcua_manager

# Singleton instance of AppState
app_state = AppState()

def get_app_state() -> AppState:
    """Dependency to provide the AppState instance."""
    return app_state