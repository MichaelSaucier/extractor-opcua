from enum import Enum

class OperationMode(Enum):
    ACTIVE = "ACTIVE_MODE"
    CONFIG = "CONFIG_MODE"
    LOG_ONLY = "LOG_ONLY"

    def __str__(self):
        return self.name.lower()