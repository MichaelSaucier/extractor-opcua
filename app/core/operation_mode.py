from enum import Enum

class OperationMode(Enum):
    ACTIVE = "ACTIVE_MODE"
    CONFIG = "CONFIG_MODE"
    LOG_ONLY = "LOG_ONLY"

    def __str__(self):
        return self.name.lower()

class ConnectionState(Enum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTED = "CONNECTED"
    CONNECTING = "CONNECTING"  # Optional: for transitional state during connection attempts
    ERROR = "ERROR"  # Optional: for failed states after max retries

    def __str__(self):
        return self.value