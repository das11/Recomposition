import fitz  # PyMuPDF
import json
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Optional
import os

@dataclass
class RawLayer:
    id: str
    name: str
    layer_type: str          # 'image', 'text', 'vector'
    bounds: dict             # {'x': float, 'y': float, 'width': float, 'height': float}
    text_content: Optional[str] = None
    font_name: Optional[str] = None
    font_size: Optional[float] = None
    font_color: Optional[str] = None
    export_path: str = ""

class AIParser:
    """
    Parses Adobe Illustrator (.ai) files without requiring Illustrator on the server.
    Uses PyMuPDF to extract PDF-compatible data (images and text) embedded in the .ai file.
    """
    def __init__(self, workspace: Path):
        self.workspace = workspace

    def parse(self, ai_file: Path) -> List[RawLayer]:
        if not ai_file.exists():
            raise FileNotFoundError(f"File not found: {ai_file}")

        # Ensure workspace dir exists for this file
        output_dir = self.workspace / ai_file.stem / "layers"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Open the .ai file directly via PyMuPDF (since it's a PDF envelope)
        doc = fitz.open(ai_file)
        
        # We usually care about the first page (artboard)
        page = doc[0]
        
        # 1. Extract Images
        layers = []
        image_list = page.get_images(full=True)
        
        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]
            smask = img_info[1]
            
            pix = fitz.Pixmap(doc, xref)
            
            # Ensure RGB colorspace before applying alpha mask or saving
            if pix.colorspace and not pix.colorspace.name in (fitz.csRGB.name, fitz.csGRAY.name):
                pix = fitz.Pixmap(fitz.csRGB, pix)
                
            if smask > 0:
                mask = fitz.Pixmap(doc, smask)
                try:
                    pix = fitz.Pixmap(pix, mask)
                except Exception:
                    pass
            
            # Save the image as PNG always to preserve alpha
            layer_id = f"layer_img_{img_idx:03d}"
            export_path = output_dir / f"{layer_id}.png"
            pix.save(str(export_path))
            pix = None # free memory

            # Get image bounding box
            # Note: PyMuPDF's page.get_image_bbox(img_name) gives us the rect on the page
            img_name = img_info[7]
            rect = page.get_image_bbox(img_name)
            
            bounds = {
                "x": rect.x0,
                "y": rect.y0,
                "width": rect.width,
                "height": rect.height
            }

            layers.append(RawLayer(
                id=layer_id,
                name=f"Image_{img_idx}",
                layer_type="image",
                bounds=bounds,
                export_path=str(export_path.relative_to(self.workspace.parent))
            ))

        # 2. Extract Text Blocks
        text_blocks = page.get_text("dict")["blocks"]
        text_idx = 0
        for block in text_blocks:
            if block["type"] != 0:  # 0 means text block, 1 means image block
                continue
                
            block_text = ""
            font_names = []
            font_sizes = []
            font_colors = []
            
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    block_text += span["text"] + " "
                    font_names.append(span["font"])
                    font_sizes.append(span["size"])
                    font_colors.append(span.get("color", 0))

            block_text = block_text.strip()
            if not block_text:
                continue
                
            # Determine dominant font and size
            dominant_font = max(set(font_names), key=font_names.count) if font_names else None
            dominant_size = max(set(font_sizes), key=font_sizes.count) if font_sizes else None
            dominant_color_int = max(set(font_colors), key=font_colors.count) if font_colors else 0
            dominant_color = f"#{dominant_color_int:06x}"
            
            bbox = block["bbox"] # (x0, y0, x1, y1)
            bounds = {
                "x": bbox[0],
                "y": bbox[1],
                "width": bbox[2] - bbox[0],
                "height": bbox[3] - bbox[1]
            }
            
            layer_id = f"layer_text_{text_idx:03d}"
            layers.append(RawLayer(
                id=layer_id,
                name=f"Text_{text_idx}",
                layer_type="text",
                bounds=bounds,
                text_content=block_text,
                font_name=dominant_font,
                font_size=dominant_size,
                font_color=dominant_color
            ))
            text_idx += 1

        # Write metadata JSON
        meta_path = output_dir / "layer_metadata.json"
        
        # Convert to dict for JSON serialization
        # Adding some top level doc info
        doc_info = {
            "source_file": ai_file.name,
            "artboard_width": page.rect.width,
            "artboard_height": page.rect.height,
            "layers": [asdict(l) for l in layers]
        }
        
        doc.close()

        with open(meta_path, "w") as f:
            json.dump(doc_info, f, indent=2)

        return layers

if __name__ == "__main__":
    import sys
    # Simple CLI test
    if len(sys.argv) < 2:
        print("Usage: python ai_parser.py <path_to_ai_file>")
        sys.exit(1)
        
    ai_file = Path(sys.argv[1])
    workspace = Path("../workspace").resolve()
    parser = AIParser(workspace=workspace)
    
    try:
        results = parser.parse(ai_file)
        print(f"Extraction successful! Found {len(results)} items.")
        print(f"Metadata saved to: {workspace / ai_file.stem / 'layers' / 'layer_metadata.json'}")
    except Exception as e:
        print(f"Error parsing file: {e}")
