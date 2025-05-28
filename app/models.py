from pydantic import BaseModel
from typing import List, Optional, Dict
from enum import Enum
class SecurityMode(Enum):
    NONE = "None"
    SIGN = "Sign"
    SIGN_AND_ENCRYPT = "SignAndEncrypt"

class SecurityPolicy(Enum):
    NONE = "None"
    BASIC128RSA15_SIGN = "Basic128Rsa15_Sign"
    BASIC256SHA256_SIGN_AND_ENCRYPT = "Basic256Sha256_SignAndEncrypt"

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

class ValidateItemsRequest(BaseModel):
    monitored_items: List[MonitoredItem]

class TEnum(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    states: Optional[Dict[int, str]] = None
    alias: Optional[str] = None

class UserIdentity(BaseModel):
    auth_method: UserIdentityType = UserIdentityType.ANONYMOUS
    username: Optional[str] = None
    password: Optional[str] = None
    certificate: Optional[str] = None
    private_key: Optional[str] = None
    
class MonitoringParameters(BaseModel):
    sampling_interval: int = 200
    queue_size: int = 25

class SubscriptionParameters(BaseModel):
    publishing_interval: int = 250

class Workarounds(BaseModel):
    use_unregistered_reads: bool = True
    additional_valid_status_codes: Optional[List[str]] = None

class Config(BaseModel):
    opcua_endpoint_url: str
    security_mode: SecurityMode = SecurityMode.NONE
    security_policy: SecurityPolicy = SecurityPolicy.NONE
    user_identity: UserIdentity = UserIdentity()
    connection_timeout_sec: int = 10
    monitoring_parameters: MonitoringParameters = MonitoringParameters()
    subscription_parameters: SubscriptionParameters = SubscriptionParameters()
    reconnect_error_threshold: int = 2
    read_retry_timeout: int = 1
    read_retry_count: int = 3
    timestamp_source: TimestampSource = TimestampSource.GATHER
    workarounds: Workarounds = Workarounds()
    monitored_items: List[MonitoredItem] = [] 
    