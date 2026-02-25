import json
from pathlib import Path
from typing import Dict

class OverridesStore:
    def __init__(self, exports_path: str = "./exports"):
        self.exports_path = Path(exports_path)
        
    def _get_file_path(self, creative_id: str) -> Path:
        return self.exports_path / creative_id / "overrides.json"
        
    def get_all(self, creative_id: str) -> Dict:
        path = self._get_file_path(creative_id)
        if not path.exists():
            return {}
        with open(path, "r") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
                
    def get_variant(self, creative_id: str, variant_id: str) -> Dict:
        data = self.get_all(creative_id)
        return data.get(variant_id, {})
        
    def update_variant(self, creative_id: str, variant_id: str, overrides: Dict) -> bool:
        path = self._get_file_path(creative_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        data = self.get_all(creative_id)
        data[variant_id] = overrides
        
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            
        return True
