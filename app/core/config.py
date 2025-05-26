import os
from pydantic_settings import BaseSettings
from transpara.internal.settings import BaseExtractorSettings
from transpara.tlogging import get_logger
from typing import Optional, Dict, Any
from asyncua import ua
import yaml
import json

logger = get_logger(__name__)

# config.py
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

    OPERATION_MODE: str = "LOG_ONLY"
    BASE_PATH: str = "/api/v1"
    OPCUA_CONFIG_PATH: str = "app/opcua_config.yaml" # to match the path in volume mount definition in deployment yaml

    # Certificate paths for OPC UA client
    CLIENT_CERT_PATH: str = "app/certs/client-cert.pem" # to match the path in volume mount definition in deployment yaml
    CLIENT_KEY_PATH: str = "app/certs/client-key.pem" # to match the path in volume mount definition in deployment yaml
    
    # Configuration loaded from YAML
    OPCUA_CONFIG: Optional[Dict[str, Any]] = None

    def load_opcua_config(self):
        """Load OPC UA configuration from a YAML file."""
        if not os.path.exists(self.OPCUA_CONFIG_PATH):
            raise FileNotFoundError(f"Configuration file not found: {self.OPCUA_CONFIG_PATH}")
        try:
            with open(self.OPCUA_CONFIG_PATH, "r") as file:
                self.OPCUA_CONFIG = yaml.safe_load(file)
                logger.tdebug("OPC UA configuration loaded:\n" + json.dumps(settings.OPCUA_CONFIG, indent=2))
        except Exception as e:
            raise RuntimeError(f"Failed to load OPC UA configuration: {e}")

    class Config:
        case_sensitive = True

# Initialize settings and load OPC UA configuration
settings = Settings()
settings.load_opcua_config()
