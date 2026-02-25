import argparse
import json
from pathlib import Path
from dataclasses import asdict
from classifier.classifier import Classifier
from classifier.manifest_schema import DraftManifest, ManifestComponent

def main():
    parser = argparse.ArgumentParser(description="Run Phase 2: Classification")
    parser.add_argument("metadata_file", type=str, help="Path to enriched_metadata.json from Phase 1")
    parser.add_argument("--rules", type=str, default="./classifier/rules.yaml", help="Path to rules.yaml")
    args = parser.parse_args()

    metadata_path = Path(args.metadata_file).resolve()
    rules_path = Path(args.rules).resolve()

    if not metadata_path.exists():
        print(f"Error: Could not find enriched metadata at {metadata_path}")
        return

    if not rules_path.exists():
        print(f"Error: Could not find rules file at {rules_path}")
        return

    print("--- Phase 2: Classification Pipeline ---")
    print(f"Input: {metadata_path.name}")
    print(f"Rules: {rules_path.name}")

    with open(metadata_path, 'r') as f:
        enriched_data = json.load(f)

    # 1. Run Classification
    print("\n1. Running Heuristic Classifier...")
    cls = Classifier(str(rules_path))
    classified_layers = cls.classify(enriched_data)
    
    print(f"   Success! Classified {len(classified_layers)} layers:")
    for c in classified_layers:
        print(f"    - {c.layer_name[:20]:<20} -> {c.assigned_slot:<15} [conf: {c.confidence:.2f}, status: {c.status}]")

    # 2. Build Draft Manifest
    print("\n2. Building Draft Manifest JSON...")
    
    components = []
    for c in classified_layers:
        layer_meta = c.metadata
        components.append(ManifestComponent(
            layer_id=c.layer_id,
            layer_name=c.layer_name,
            assigned_slot=c.assigned_slot,
            confidence=c.confidence,
            status=c.status,
            text_content=layer_meta.get("text_content"),
            font_name=layer_meta.get("font_name"),
            font_size=layer_meta.get("font_size"),
            font_color=layer_meta.get("font_color"),
            export_path=layer_meta.get("export_path", ""),
            intrinsic_width=int(layer_meta.get("bounds", {}).get("width", 0)),
            intrinsic_height=int(layer_meta.get("bounds", {}).get("height", 0))
        ))
        
    creative_id = Path(enriched_data["source_file"]).stem
    
    manifest = DraftManifest(
        creative_id=creative_id,
        source_file=enriched_data["source_file"],
        artboard_width=int(enriched_data["artboard_width"]),
        artboard_height=int(enriched_data["artboard_height"]),
        components=components
    )
    
    output_path = metadata_path.parent / f"{creative_id}_draft_manifest.json"
    with open(output_path, 'w') as f:
        f.write(manifest.model_dump_json(indent=2))
        
    print(f"   Success! Draft manifest saved to: {output_path}")

if __name__ == "__main__":
    main()
