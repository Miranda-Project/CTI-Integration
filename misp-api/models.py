"""Pydantic request models shared by API routers and schema re-export modules."""

from pydantic import BaseModel
from typing import Optional, List, Dict, Any

class FeedCreate(BaseModel):
    """Request body for creating a MISP feed."""

    name: str
    provider: str
    url: str
    enabled: bool = True
    distribution: int = 0
    tag: str
    source_format: str = "misp"

class AttributeCreate(BaseModel):
    """Request body for creating an attribute inside a new MISP event."""

    type: str
    category: str
    value: str
    to_ids: bool = True

class EventCreate(BaseModel):
    """Request body for creating a MISP event with optional attributes."""

    info: str
    threat_level_id: int = 2  # 1: high, 2: medium, 3: low, 4: undefined
    analysis: int = 0         # 0: initial, 1: ongoing, 2: complete
    distribution: int = 0     # 0: your org only, 1: community, 2: connected orgs, etc.
    attributes: Optional[List[AttributeCreate]] = []

class CustomStixIndicatorImport(BaseModel):
    """Request body for importing a custom STIX-like indicator payload."""

    data: Dict[str, Any]
