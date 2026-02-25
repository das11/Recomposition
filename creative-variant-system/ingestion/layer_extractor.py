import re
from dataclasses import dataclass, field
from typing import List, Optional
from .ai_parser import RawLayer

@dataclass
class EnrichedLayer:
    id: str
    name: str
    layer_type: str
    bounds: dict
    normalised_bounds: dict           # x, y, w, h as 0.0-1.0 of artboard
    position_zone: str                # top-left, top-right, center, bottom-strip, etc.
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]
    font_color: Optional[str]
    text_char_count: Optional[int]
    text_line_count: Optional[int]
    contains_currency: bool = False
    contains_regulatory: bool = False
    contains_url: bool = False
    is_large_text: bool = False       # font_size > 30
    is_small_text: bool = False       # font_size < 14
    export_path: str = ""
    hints: List[str] = field(default_factory=list)

REGULATORY_PATTERNS = [
    r'maharera', r'rera', r'disclaimer', r'pr\d{10,}',
    r'registration', r'approved by'
]

CURRENCY_PATTERNS = [r'₹', r'cr\.', r'lakh', r'crore', r'rs\.?']

class LayerExtractor:
    """
    Takes raw layers (images, text) extracted by AIParser and computes derived properties
    such as normalized positions and semantic hints which the Classifier will use.
    """
    def __init__(self, artboard_width: float, artboard_height: float):
        self.aw = artboard_width
        self.ah = artboard_height

    def enrich(self, raw_layers: List[RawLayer]) -> List[EnrichedLayer]:
        return [self._enrich_layer(l) for l in raw_layers]

    def _enrich_layer(self, layer: RawLayer) -> EnrichedLayer:
        nb = self._normalise_bounds(layer.bounds)
        zone = self._compute_zone(nb)

        text = layer.text_content or ""
        text_lower = text.lower()

        hints = []
        if zone in ["top-right", "top-left"]:
            hints.append("header_region")
        if zone in ["bottom-strip", "bottom-left", "bottom-right"]:
            hints.append("footer_region")
        if nb["w"] > 0.4 and nb["h"] > 0.4:
            hints.append("dominant_element")

        return EnrichedLayer(
            id=layer.id,
            name=layer.name,
            layer_type=layer.layer_type,
            bounds=layer.bounds,
            normalised_bounds=nb,
            position_zone=zone,
            text_content=text or None,
            font_name=layer.font_name,
            font_size=layer.font_size,
            font_color=layer.font_color,
            text_char_count=len(text) if text else None,
            text_line_count=text.count("\n") + 1 if text else None,
            contains_currency=bool(re.search("|".join(CURRENCY_PATTERNS), text_lower)),
            contains_regulatory=bool(re.search("|".join(REGULATORY_PATTERNS), text_lower)),
            contains_url=bool(re.search(r'https?://|www\.', text_lower)),
            is_large_text=(layer.font_size or 0) > 30,
            is_small_text=0 < (layer.font_size or 0) < 14,
            export_path=layer.export_path,
            hints=hints
        )

    def _normalise_bounds(self, bounds: dict) -> dict:
        # Avoid division by zero
        aw = max(self.aw, 1.0)
        ah = max(self.ah, 1.0)
        
        return {
            "x": max(0.0, bounds["x"]) / aw,
            "y": max(0.0, bounds["y"]) / ah,
            "w": bounds["width"] / aw,
            "h": bounds["height"] / ah,
        }

    def _compute_zone(self, nb: dict) -> str:
        cx = nb["x"] + nb["w"] / 2
        cy = nb["y"] + nb["h"] / 2

        if cy < 0.25:
            v = "top"
        elif cy > 0.75:
            v = "bottom"
        else:
            v = "mid"

        if cx < 0.33:
            h = "left"
        elif cx > 0.66:
            h = "right"
        else:
            h = "center"

        # Check for thin horizontal elements
        if nb["h"] < 0.1 and nb["w"] > 0.5:
            if v == "bottom":
                return "bottom-strip"
            elif v == "top":
                return "top-strip"
            return "strip"
            
        if v == "top" and h == "right":
            return "top-right"
        if v == "top" and h == "left":
            return "top-left"
        if v == "bottom":
            if h == "left":
                return "bottom-left"
            if h == "right":
                return "bottom-right"
            return "bottom-center"

        return f"{v}-{h}"
