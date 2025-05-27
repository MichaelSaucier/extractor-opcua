from pydantic import BaseModel
from typing import List, Optional, Dict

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