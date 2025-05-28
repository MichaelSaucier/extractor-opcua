import asyncio
import os
from pydantic_settings import BaseSettings
from transpara.internal.settings import BaseExtractorSettings
from transpara.tlogging import get_logger
from typing import Optional, Dict, Any
import yaml
import json
from app.core.operation_mode import OperationMode

logger = get_logger(__name__)

class Settings(BaseExtractorSettings):
    LOG_LEVEL: Optional[str] = "TDEBUG"
    DATASET_NAME: str = "OPCUA_EXTRACTOR"
    TSTORE_API_URL: str = "http://192.168.10.100/tstore/"
    TSTORE_FLUSH_SIZE: int = 50
    OUTPUT_BATCH_SIZE: int = 5
    TSTORE_FLUSH_INTERVAL_SECONDS: int = 10
    SOURCE_TZ: str = "UTC"
    LOG_ENQUEUING: bool = False
    EXTRACTOR_PREFIX: str = "OPCUA"
    OPERATION_MODE: str = "CONFIG_MODE"
    BASE_PATH: str = "/api/v1"
    OPCUA_CONFIG_PATH: str = "app/opcua_config.yaml"
    CLIENT_CERT_PATH: str = "app/certs/client-cert.pem"
    CLIENT_KEY_PATH: str = "app/certs/client-key.pem"
    OPCUA_CONFIG: Optional[Dict[str, Any]] = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._config_update_event = None  # Defer initialization

    def initialize_event(self):
        """Initialize _config_update_event in the current event loop."""
        if self._config_update_event is None:
            self._config_update_event = asyncio.Event()
            logger.tdebug("Initialized config update event.")

    def load_opcua_config(self):
        """Load OPC UA configuration from a YAML file."""
        if not os.path.exists(self.OPCUA_CONFIG_PATH):
            raise FileNotFoundError(f"Configuration file not found: {self.OPCUA_CONFIG_PATH}")
        try:
            with open(self.OPCUA_CONFIG_PATH, "r") as file:
                self.OPCUA_CONFIG = yaml.safe_load(file)
                logger.tdebug(f"OPC UA configuration loaded:\n{json.dumps(self.OPCUA_CONFIG, indent=2)}")
        except Exception as e:
            logger.error(f"Failed to load OPC UA configuration: {e}")
            raise RuntimeError(f"Failed to load OPC UA configuration: {e}")

    async def wait_for_config_update(self):
        """Wait for a configuration update event."""
        if self._config_update_event is None:
            self.initialize_event()
        await self._config_update_event.wait()
        self._config_update_event.clear()
        logger.tdebug("Config update event cleared.")
        return self

    class Config:
        case_sensitive = True
        json_encoders = {OperationMode: lambda x: x.value}

settings = Settings()
settings.load_opcua_config()