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
    AES256SHA256RSAOAEP = "Aes256Sha256RsaOaep"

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
    username: Optional[str] = None
    password: Optional[str] = None
    certificate: Optional[str] = None
    private_key: Optional[str] = None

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
    opcua_endpoint_url: str
    security_mode: SecurityMode = SecurityMode.NONE
    security_policy: SecurityPolicy = SecurityPolicy.NONE
    user_identity: UserIdentity = UserIdentity()
    connection_timeout_sec: int = 10
    monitoring_parameters: MonitoringParameters = MonitoringParameters()
    subscription_parameters: SubscriptionParameters = SubscriptionParameters()
    reconnect_error_threshold: int = 2
    read_retry_timeout: float = 1
    read_retry_count: int = 3
    timestamp_source: TimestampSource = TimestampSource.GATHER
    workarounds: Workarounds = Workarounds()
    monitored_items: List[MonitoredItem] = []

    class Config:
        use_enum_values = True

class OpcuaExtractorProperties(BaseModel):
    log_level: str = "TDEBUG"
    dataset_name: str = "OPCUA_EXTRACTOR"
    operation_mode: OperationMode = OperationMode.CONFIG
    base_path: str = "/api/v1"
    tstore_api_url: str = "http://192.168.10.100/tstore/"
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