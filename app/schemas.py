from pydantic import BaseModel
from typing import List, Optional, Dict
from enum import Enum
from app.core.operation_mode import OperationMode

class SecurityMode(Enum):
    NONE = "None"
    SIGN = "Sign"
    SIGN_AND_ENCRYPT = "SignAndEncrypt"

class SecurityPolicy(Enum):
    NONE = "None"
    BASIC128RSA15 = "Basic128Rsa15"
    BASIC256 = "Basic256"    
    BASIC256SHA256 = "Basic256Sha256"
    AES128SHA256RSAOAEP = "Aes128Sha256RsaOaep"
    AES256SHA256RSAPSS = "Aes256Sha256RsaPss"

class TimestampSource(Enum):
    GATHER = "gather"
    SERVER = "server"
    SOURCE = "source"

class UserIdentityType(Enum):
    ANONYMOUS = "Anonymous"
    USERNAME_PASSWORD = "UserName"
    CERTIFICATE = "Certificate"

class MonitoredItem(BaseModel):
    node_id: str
    tstore_labels: Optional[Dict[str, str]] = None
    sampling_interval: Optional[int] = None

    class Config:
        use_enum_values = True

class ValidateItemsRequest(BaseModel):
    monitored_items: List[MonitoredItem]

    class Config:
        use_enum_values = True

class TEnum(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    states: Optional[Dict[int, str]] = None
    alias: Optional[str] = None

    class Config:
        use_enum_values = True

class UserIdentity(BaseModel):
    auth_method: UserIdentityType = UserIdentityType.ANONYMOUS
    username: Optional[str] = ""
    password: Optional[str] = ""
    certificate: Optional[str] = ""
    private_key: Optional[str] = ""

    class Config:
        use_enum_values = True

class MonitoringParameters(BaseModel):
    sampling_interval: int = 200
    queue_size: int = 25

    class Config:
        use_enum_values = True

class SubscriptionParameters(BaseModel):
    publishing_interval: int = 250

    class Config:
        use_enum_values = True

class Workarounds(BaseModel):
    use_unregistered_reads: bool = True
    additional_valid_status_codes: Optional[List[str]] = None

    class Config:
        use_enum_values = True

class Config(BaseModel):
    # Connection Settings
    opcua_endpoint_url: str
    connection_timeout_sec: int = 30

    # Security Settings
    security_mode: SecurityMode = SecurityMode.NONE
    security_policy: SecurityPolicy = SecurityPolicy.NONE
    user_identity: UserIdentity = UserIdentity()

    # Monitoring and Subscription Parameters
    monitoring_parameters: MonitoringParameters = MonitoringParameters()
    subscription_parameters: SubscriptionParameters = SubscriptionParameters()

    # Retry and Reconnection Settings
    reconnect_error_threshold: int = 3
    connection_retry_initial_delay: Optional[float] = 2.0  
    connection_retry_count: Optional[int] = 3              
    read_retry_initial_delay: Optional[float] = 2
    read_retry_count: int = 3

    # Timestamp and Workarounds
    timestamp_source: TimestampSource = TimestampSource.GATHER
    workarounds: Workarounds = Workarounds()

    # Monitored Items
    monitored_items: List[MonitoredItem] = []

    class Config:
        use_enum_values = True
        extra = "allow" # Allow unknown fields

class OpcuaExtractorProperties(BaseModel):
    log_level: str = "TDEBUG"
    dataset_name: str = "OPCUA_EXTRACTOR"
    operation_mode: OperationMode = OperationMode.CONFIG
    base_path: str = "/api/v1"
    tstore_api_url: str = "http://192.168.20.100/tstore/"
    tstore_flush_interval_seconds: int = 10
    tstore_flush_size: int = 50
    output_batch_size: int = 5
    source_tz: str = "UTC"
    log_enqueuing: bool = False
    opcua_config: Config

    class Config:
        use_enum_values = True


class TestConnectionRequest(BaseModel):
    opcua_endpoint_url: str
    user_identity: Optional[UserIdentity] = UserIdentity()
    security_mode: Optional[SecurityMode] = SecurityMode.NONE
    security_policy: Optional[SecurityPolicy] = SecurityPolicy.NONE
    connection_timeout_sec: Optional[int] = 30

    class Config:
        use_enum_values = True