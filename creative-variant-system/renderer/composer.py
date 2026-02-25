from pathlib import Path
import json

class Composer:
    def __init__(self, workspace_path: str):
        self.workspace = Path(workspace_path)
        
    def compose(self, creative_id: str, variant_id: str, width: int, height: int, archetype_name: str, overrides: dict = None) -> dict:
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
                export_path = comps[slot_name]['export_path']
                abs_path = (self.workspace.parent / export_path).resolve()
                return f"file://{abs_path}"
            return ""

        context = {
            "canvas_width": width,
            "canvas_height": height,
            
            # Text Elements
            "headline_text": comps.get("headline", {}).get("text_content", ""),
            "headline_color": comps.get("headline", {}).get("font_color", "#1a1a1a"),
            "sub_headline_text": comps.get("sub_headline", {}).get("text_content", ""),
            "sub_headline_color": comps.get("sub_headline", {}).get("font_color", "#444"),
            "price_text": comps.get("price_block", {}).get("text_content", ""),
            "price_color": comps.get("price_block", {}).get("font_color", "#1a1a1a"),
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
        
        # Define Absolute Positional Grid (Fractional based on canvas size)
        layout_fractions = {
            "hero_image": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
            "logo": {"x": 0.8, "y": 0.05, "w": 0.15, "h": 0.15},
            "headline": {"x": 0.1, "y": 0.1, "w": 0.8, "h": "auto"},
            "sub_headline": {"x": 0.1, "y": 0.35, "w": 0.8, "h": "auto"},
            "price": {"x": 0.1, "y": 0.5, "w": 0.8, "h": "auto"},
            "cta": {"x": 0.1, "y": 0.65, "w": 0.3, "h": "auto"},
            "legal": {"x": 0.8, "y": 0.9, "w": 0.15, "h": 0.05},
        }

        if archetype_name == "leaderboard":
            layout_fractions = {
                "hero_image": {"x": 0.0, "y": 0.0, "w": 0.6, "h": 1.0},
                "logo": {"x": 0.8, "y": 0.05, "w": 0.15, "h": 0.15},
                "headline": {"x": 0.65, "y": 0.25, "w": 0.3, "h": "auto"},
                "sub_headline": {"x": 0.65, "y": 0.5, "w": 0.3, "h": "auto"},
                "price": {"x": 0.65, "y": 0.65, "w": 0.3, "h": "auto"},
                "cta": {"x": 0.65, "y": 0.8, "w": 0.2, "h": "auto"},
                "legal": {"x": 0.9, "y": 0.9, "w": 0.08, "h": 0.05},
            }
            context["hero_bg_size"] = "contain" if comps.get("hero_image", {}).get("intrinsic_width", 0) > comps.get("hero_image", {}).get("intrinsic_height", 0) * 2 else "cover"
            
        elif archetype_name == "square":
            layout_fractions = {
                "hero_image": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 0.5},
                "logo": {"x": 0.8, "y": 0.55, "w": 0.15, "h": 0.1},
                "headline": {"x": 0.05, "y": 0.55, "w": 0.7, "h": "auto"},
                "sub_headline": {"x": 0.05, "y": 0.75, "w": 0.9, "h": "auto"},
                "price": {"x": 0.05, "y": 0.82, "w": 0.9, "h": "auto"},
                "cta": {"x": 0.05, "y": 0.89, "w": 0.3, "h": "auto"},
                "legal": {"x": 0.85, "y": 0.95, "w": 0.1, "h": 0.05},
            }
            context["hero_bg_size"] = "contain"
            
        elif archetype_name == "skyscraper":
            layout_fractions = {
                "hero_image": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 0.4},
                "logo": {"x": 0.1, "y": 0.45, "w": 0.8, "h": 0.1},
                "headline": {"x": 0.1, "y": 0.55, "w": 0.8, "h": "auto"},
                "sub_headline": {"x": 0.1, "y": 0.7, "w": 0.8, "h": "auto"},
                "price": {"x": 0.1, "y": 0.75, "w": 0.8, "h": "auto"},
                "cta": {"x": 0.1, "y": 0.85, "w": 0.8, "h": "auto"},
                "legal": {"x": 0.1, "y": 0.95, "w": 0.8, "h": 0.05},
            }
            context["hero_bg_size"] = "contain" if comps.get("hero_image", {}).get("intrinsic_height", 0) > comps.get("hero_image", {}).get("intrinsic_width", 0) * 2 else "cover"

        # Apply structured positions
        layout = {}
        for slot, fracs in layout_fractions.items():
            layout[slot] = {
                "x": int(fracs["x"] * width),
                "y": int(fracs["y"] * height),
                "w": int(fracs["w"] * width),
                "h": int(fracs["h"] * height) if isinstance(fracs["h"], float) else fracs["h"]
            }

        # Apply user overrides directly into the layout block
        if overrides:
            for slot, style in overrides.items():
                if style.get("hidden"):
                    # Wipe the content so Jinja omits the DOM block completely
                    if slot == "hero_image": context["hero_image_path"] = ""
                    elif slot == "logo": context["logo_path"] = ""
                    elif slot == "legal": context["legal_visible"] = False
                    elif slot == "headline": context["headline_text"] = ""
                    elif slot == "sub_headline": context["sub_headline_visible"] = False
                    elif slot == "price": context["price_visible"] = False
                    elif slot == "cta": context["cta_text"] = ""
                    
                if slot in layout:
                    if "x" in style: layout[slot]["x"] = int(style["x"])
                    if "y" in style: layout[slot]["y"] = int(style["y"])
                    # Dimension can be strings (e.g., '120px') from React Rnd
                    if "width" in style: layout[slot]["w"] = style["width"]
                    if "height" in style: layout[slot]["h"] = style["height"]
                    if "fontSize" in style: layout[slot]["fontSize"] = int(style["fontSize"])

        context["layout"] = layout

        # Generate CSS positional overrides for Jinja
        css = []
        for slot, dims in layout.items():
            selector = f".{slot.replace('_', '-')}" if slot != "hero_image" else ".hero-panel"
            if slot == "logo":
                selector = ".logo-container"
            elif slot == "legal":
                selector = ".legal-container"
            elif slot == "price":
                selector = ".price-block"
            
            rules = [
                "position: absolute !important;",
                f"left: {dims['x']}px !important;",
                f"top: {dims['y']}px !important;"
            ]
            
            
            w = dims['w']
            h = dims['h']
            rules.append(f"width: {w if isinstance(w, str) else f'{w}px'} !important;")
            
            if h != "auto":
                rules.append(f"height: {h if isinstance(h, str) else f'{h}px'} !important;")
                
            # Direct font size overwrite
            if "fontSize" in dims:
                rules.append(f"font-size: {dims['fontSize']}px !important;")
                
            css.append(f"{selector} {{ {' '.join(rules)} }}")
            
        context["overrides_css"] = "\n".join(css)
            
        return context
