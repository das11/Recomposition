import yaml
from dataclasses import dataclass
from typing import List, Tuple
import os

CONFIDENCE_THRESHOLD_AUTO = 0.85   # Auto-assign above this
CONFIDENCE_THRESHOLD_FLAG = 0.50   # Flag for review below this

@dataclass
class ClassifiedLayer:
    layer_id: str
    layer_name: str
    assigned_slot: str
    confidence: float
    rule_matched: str
    status: str   # "auto" | "review" | "unclassified"
    metadata: dict # Original enriched metadata for this layer

class Classifier:
    """
    Applies heuristic rules (from a YAML file) against EnrichedLayers to
    determine their semantic role (Logo, Headline, CTA, etc.)
    """
    def __init__(self, rules_path: str):
        if not os.path.exists(rules_path):
            raise FileNotFoundError(f"Rules file not found at {rules_path}")
            
        with open(rules_path, 'r') as f:
            self.rules = yaml.safe_load(f).get("rules", [])

    def classify(self, enriched_data: dict) -> List[ClassifiedLayer]:
        results = []
        layers = enriched_data.get("layers", [])
        
        for layer in layers:
            slot, confidence, rule_id = self._match_rules(layer)
            
            if confidence >= CONFIDENCE_THRESHOLD_AUTO:
                status = "auto"
            elif confidence >= CONFIDENCE_THRESHOLD_FLAG:
                status = "review"
            else:
                status = "unclassified"
            
            results.append(ClassifiedLayer(
                layer_id=layer["id"],
                layer_name=layer["name"],
                assigned_slot=slot,
                confidence=confidence,
                rule_matched=rule_id,
                status=status,
                metadata=layer
            ))
        return results

    def _match_rules(self, layer: dict) -> Tuple[str, float, str]:
        best_slot = "unknown"
        best_confidence = 0.0
        best_rule = "none"

        for rule in self.rules:
            if self._evaluate_conditions(layer, rule.get("conditions", [])):
                if rule["confidence"] > best_confidence:
                    best_confidence = rule["confidence"]
                    best_slot = rule["slot"]
                    best_rule = rule["id"]

        return best_slot, best_confidence, best_rule

    def _evaluate_conditions(self, layer: dict, conditions: list) -> bool:
        for condition_group in conditions:
            # Each item in the conditions list is a dict of constraints
            if not self._check_condition(layer, condition_group):
                return False
        return True

    def _check_condition(self, layer: dict, condition: dict) -> bool:
        # Evaluate each condition key against layer properties
        for key, value in condition.items():
            if key == "OR":
                # 'value' is a dict of conditions where AT LEAST ONE must be true
                if not any(self._check_condition(layer, {k: v}) for k, v in value.items()):
                    return False
            elif key == "layer_type":
                allowed = value if isinstance(value, list) else [value]
                if layer.get("layer_type") not in allowed:
                    return False
            elif key == "name_contains":
                allowed = value if isinstance(value, list) else [value]
                name = layer.get("name", "").lower()
                if not any(v.lower() in name for v in allowed):
                    return False
            elif key == "is_large_text":
                if layer.get("is_large_text", False) != value:
                    return False
            elif key == "is_small_text":
                if layer.get("is_small_text", False) != value:
                    return False
            elif key == "contains_currency":
                if layer.get("contains_currency", False) != value:
                    return False
            elif key == "contains_regulatory":
                if layer.get("contains_regulatory", False) != value:
                    return False
            elif key == "contains_url":
                if layer.get("contains_url", False) != value:
                    return False
            elif key == "position_zone":
                allowed = value if isinstance(value, list) else [value]
                if layer.get("position_zone") not in allowed:
                    return False
            elif key == "normalised_w_min":
                nb = layer.get("normalised_bounds", {})
                if nb.get("w", 0) < value:
                    return False
            elif key == "normalised_w_max":
                nb = layer.get("normalised_bounds", {})
                if nb.get("w", 1) > value:
                    return False
            elif key == "normalised_h_min":
                nb = layer.get("normalised_bounds", {})
                if nb.get("h", 0) < value:
                    return False
            elif key == "text_char_count_max":
                char_ct = layer.get("text_char_count")
                if char_ct is not None and char_ct > value:
                    return False
            elif key == "text_char_count_min":
                char_ct = layer.get("text_char_count")
                if char_ct is None or char_ct < value:
                    return False
            elif key == "text_line_count_min":
                line_ct = layer.get("text_line_count")
                if line_ct is None or line_ct < value:
                    return False
            elif key == "hints_contains":
                hints = layer.get("hints", [])
                if value not in hints:
                    return False
        return True
