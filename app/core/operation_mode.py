from enum import StrEnum

class OperationMode(StrEnum):
    CONFIG = 'CONFIG_MODE'
    ACTIVE = 'ACTIVE_MODE'

    def __str__(self):
        return self.name.lower()