import os
from pydantic_settings import BaseSettings
from transpara.internal.settings import BaseExtractorSettings
from typing import Optional, Dict, Any
from asyncua import ua
import yaml

# config.py
class Settings(BaseExtractorSettings):
    LOG_LEVEL: Optional[str] = "TDEBUG"
    OPCUA_ENDPOINT_URL: str = "opc.tcp://192.168.1.5:53530/OPCUA/SimulationServer"
    SECURITY_MODE: str = "None" # Options: "None", "Sign", "SignAndEncrypt"
    SECURITY_POLICY: str = "None" # Options: "None", "Basic128Rsa15", "Basic256", "Basic256Sha256"
    
    USER_IDENTITY_TYPE: str = "Anonymous"
    USER_NAME: Optional[str] = None
    USER_PASSWORD: Optional[str] = None
    CLIENT_CERTIFICATE_PATH: Optional[str] = None #"path/to/certificate.pem"
    CLIENT_PRIVATE_KEY_PATH: Optional[str] = None #"path/to/private-key.pem"
    OPERATION_MODE: str = "CONFIG_MODE"
    BASE_PATH: str = "/api/v1"
    OPCUA_CONFIG_PATH: str = "app/opcua_config.yaml"
    
    # Configuration loaded from YAML
    OPCUA_CONFIG: Optional[Dict[str, Any]] = None

    def load_opcua_config(self):
        """Load OPC UA configuration from a YAML file."""
        if not os.path.exists(self.OPCUA_CONFIG_PATH):
            raise FileNotFoundError(f"Configuration file not found: {self.OPCUA_CONFIG_PATH}")
        try:
            with open(self.OPCUA_CONFIG_PATH, "r") as file:
                self.OPCUA_CONFIG = yaml.safe_load(file)
        except Exception as e:
            raise RuntimeError(f"Failed to load OPC UA configuration: {e}")

    class Config:
        case_sensitive = True

# Initialize settings and load OPC UA configuration
settings = Settings()
settings.load_opcua_config()
