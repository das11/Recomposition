from typing import Optional, Dict
import json
from pathlib import Path
from classifier.manifest_schema import DraftManifest

class ManifestStore:
    def __init__(self, workspace_path: str = "./workspace"):
        self.workspace = Path(workspace_path)
    
    def _get_manifest_path(self, creative_id: str) -> Path:
        # We assume the layer extraction created a folder named after the file stem
        return self.workspace / creative_id / "layers" / f"{creative_id}_draft_manifest.json"

    def get(self, creative_id: str) -> Optional[Dict]:
        path = self._get_manifest_path(creative_id)
        if not path.exists():
            return None
        with open(path, "r") as f:
            return json.load(f)

    def update_component(self, creative_id: str, layer_id: str, update: dict) -> bool:
        manifest_data = self.get(creative_id)
        if not manifest_data:
            return False
            
        updated = False
        for comp in manifest_data.get("components", []):
            if comp["layer_id"] == layer_id:
                # Update allowed fields
                if "assigned_slot" in update:
                    comp["assigned_slot"] = update["assigned_slot"]
                if "status" in update:
                    comp["status"] = update["status"]
                updated = True
                break
                
        if updated:
            with open(self._get_manifest_path(creative_id), "w") as f:
                json.dump(manifest_data, f, indent=2)
            return True
        return False

    def lock(self, creative_id: str, confirmed_by: str) -> bool:
        manifest_data = self.get(creative_id)
        if not manifest_data:
            return False
            
        manifest_data["status"] = "locked"
        manifest_data["confirmed_by"] = confirmed_by
        
        with open(self._get_manifest_path(creative_id), "w") as f:
            json.dump(manifest_data, f, indent=2)
        return True

    def unlock(self, creative_id: str) -> bool:
        manifest_data = self.get(creative_id)
        if not manifest_data:
            return False
            
        manifest_data["status"] = "draft"
        if "confirmed_by" in manifest_data:
            del manifest_data["confirmed_by"]
            
        with open(self._get_manifest_path(creative_id), "w") as f:
            json.dump(manifest_data, f, indent=2)
        return True
