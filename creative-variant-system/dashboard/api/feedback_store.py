import json
import os
from pathlib import Path
from pydantic import BaseModel
from typing import Dict, Optional

class VariantFeedback(BaseModel):
    status: str # "approved", "rejected", "pending"
    comment: Optional[str] = None

class FeedbackStore:
    def __init__(self, exports_path: str = "./exports"):
        self.exports_dir = Path(exports_path)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        
    def _get_feedback_path(self, creative_id: str) -> Path:
        creative_dir = self.exports_dir / creative_id
        creative_dir.mkdir(parents=True, exist_ok=True)
        return creative_dir / "feedback.json"

    def get_all_feedback(self, creative_id: str) -> dict:
        """Returns the feedback dictionary for a creative: {variant_id: {status: str, comment: str}}"""
        path = self._get_feedback_path(creative_id)
        if not path.exists():
            return {}
        try:
            with open(path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
            
    def update_feedback(self, creative_id: str, variant_id: str, feedback: VariantFeedback) -> bool:
        """Update feedback for a specific variant"""
        data = self.get_all_feedback(creative_id)
        data[variant_id] = {
            "status": feedback.status,
            "comment": feedback.comment
        }
        
        path = self._get_feedback_path(creative_id)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        return True
