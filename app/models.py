from pydantic import BaseModel
from typing import List, Optional, Dict

class MonitoredItem(BaseModel):
    name: str
    node_id: str
    default_tags: Optional[Dict[str, str]] = None

class ValidateItemsRequest(BaseModel):
    monitored_items: List[MonitoredItem]