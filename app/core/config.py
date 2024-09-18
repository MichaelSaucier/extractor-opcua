from pydantic_settings import BaseSettings
from transpara.internal.settings import BaseExtractorSettings
from typing import Optional, Dict, Any
from asyncua import ua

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
    
    MONITORED_ITEMS: Dict[str, Any] = {
        "item1": {"name": "Pressure", "nodeId": "ns=3;i=1003"},
        "item2": {"name": "Temperature", "nodeId": "ns=3;i=1005"}
    }
    
    class Config:
        case_sensitive = True

settings = Settings()
