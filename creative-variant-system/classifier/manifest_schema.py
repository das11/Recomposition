from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class ManifestComponent(BaseModel):
    layer_id: str
    layer_name: str
    assigned_slot: str
    confidence: float
    status: str = Field(pattern="^(auto|review|unclassified|decorative)$")
    
    # Metadata carried over from extraction
    text_content: Optional[str] = None
    font_name: Optional[str] = None
    font_size: Optional[float] = None
    font_color: Optional[str] = None
    export_path: str
    
    # Intrinsic geometric dimensions for the crop calculations later
    intrinsic_width: int
    intrinsic_height: int

class DraftManifest(BaseModel):
    creative_id: str
    source_file: str
    artboard_width: int
    artboard_height: int
    status: str = "draft"
    generated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    
    components: List[ManifestComponent]
