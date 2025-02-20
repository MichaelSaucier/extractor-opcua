from pydantic import BaseModel
from typing import List, Optional, Dict

class MonitoredItem(BaseModel):
    name: str
    node_id: str
    default_tags: Optional[Dict[str, str]] = None

class ValidateItemsRequest(BaseModel):
    monitored_items: List[MonitoredItem]

class TEnum(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    states: Optional[Dict[int, str]] = None
    alias: Optional[str] = None