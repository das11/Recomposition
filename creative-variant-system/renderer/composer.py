from pathlib import Path
import json

class Composer:
    def __init__(self, workspace_path: str):
        self.workspace = Path(workspace_path)
        
    def compose(self, creative_id: str, variant_id: str, width: int, height: int, archetype_name: str) -> dict:
        """
        Takes a locked manifest and maps its components to a specific archetype layout.
        Returns a dict that will be passed directly to the Jinja template context.
        """
        manifest_path = self.workspace / creative_id / "layers" / f"{creative_id}_draft_manifest.json"
        
        if not manifest_path.exists():
            raise FileNotFoundError(f"Locked manifest not found at {manifest_path}")
            
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
            
        # Create a fast lookup map of the components
        comps = {c["assigned_slot"]: c for c in manifest.get("components", []) if c["status"] in ["auto", "locked", "review"]}
        
        # Build the context payload for Jinja
        # We parse relative export_paths to absolute so the headless browser can load them from disk
        
        layer_dir = self.workspace / creative_id / "layers"
        
        def _get_path(slot_name):
            if slot_name in comps and comps[slot_name].get("export_path"):
                return f"file://{layer_dir / comps[slot_name]['export_path']}"
            return ""

        context = {
            "canvas_width": width,
            "canvas_height": height,
            
            # Text Elements
            "headline_text": comps.get("headline", {}).get("text_content", ""),
            "sub_headline_text": comps.get("sub_headline", {}).get("text_content", ""),
            "price_text": comps.get("price_block", {}).get("text_content", ""),
            "cta_text": comps.get("cta", {}).get("text_content", "Learn More"),
            
            # Visual Elements
            "logo_path": _get_path("logo"),
            "hero_image_path": _get_path("hero_image"),
            "bg_color_path": _get_path("bg_color"),
            "legal_path": _get_path("legal"),
            
            # Styling hints passed to CSS
            "hero_anchor": "center center",  # Could be dynamically parsed from manifest in the future
            
            # Visibility toggles based on size (rough responsive design via context)
            "sub_headline_visible": "sub_headline" in comps and height > 250,
            "price_visible": "price_block" in comps and height > 200,
            "legal_visible": "legal" in comps and width >= 300,
            "divider_visible": height > 400
        }
        
        # Setup defaults to prevent jinja template errors
        context["flex_direction"] = "row"
        context["hero_panel_width_pct"] = 100
        context["hero_panel_height_pct"] = 100
        context["info_panel_width_pct"] = 100
        context["info_panel_height_pct"] = 100
        
        # Example specific archetype logic
        if archetype_name == "leaderboard":
            context["flex_direction"] = "row"
            context["hero_panel_width_pct"] = 60
            context["info_panel_width_pct"] = 40
            # If the image is structural/vector, 'contain' often works better than 'cover'
            # We can use a heuristic: if width > height significantly, it might be a banner bg
            context["hero_bg_size"] = "contain" if comps.get("hero_image", {}).get("intrinsic_width", 0) > comps.get("hero_image", {}).get("intrinsic_height", 0) * 2 else "cover"
            
        elif archetype_name == "square":
            context["flex_direction"] = "column"
            context["hero_panel_height_pct"] = 50
            context["info_panel_height_pct"] = 50
            context["hero_bg_size"] = "contain"
            
        elif archetype_name == "skyscraper":
            context["flex_direction"] = "column"
            context["hero_panel_height_pct"] = 40
            context["info_panel_height_pct"] = 60
            context["hero_bg_size"] = "contain" if comps.get("hero_image", {}).get("intrinsic_height", 0) > comps.get("hero_image", {}).get("intrinsic_width", 0) * 2 else "cover"
            
        return context
