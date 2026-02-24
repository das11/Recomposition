import argparse
import json
from pathlib import Path
from dataclasses import asdict
from ingestion import AIParser, LayerExtractor

def main():
    parser = argparse.ArgumentParser(description="Run Phase 1: Ingestion and Enrichment")
    parser.add_argument("ai_file", type=str, help="Path to the .ai file to parse")
    parser.add_argument("--workspace", type=str, default="./workspace", help="Path to workspace directory")
    args = parser.parse_args()

    ai_path = Path(args.ai_file).resolve()
    workspace_path = Path(args.workspace).resolve()

    if not ai_path.exists():
        print(f"Error: Could not find file {ai_path}")
        return

    print("--- Phase 1: Ingestion Pipeline ---")
    print(f"Input file: {ai_path.name}")
    print(f"Workspace: {workspace_path}")

    # Step 1: Parse the file
    print("\n1. Parsing PDF components from .ai envelope...")
    ai_parser = AIParser(workspace=workspace_path)
    try:
        raw_layers = ai_parser.parse(ai_path)
        print(f"   Success! Extracted {len(raw_layers)} raw layers (images & text).")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"   Failed parsing: {e}")
        return

    # To proceed with enrichment, we need artboard dimensions.
    # The parser saves this in the layer_metadata.json
    metadata_path = workspace_path / ai_path.stem / "layers" / "layer_metadata.json"
    with open(metadata_path, 'r') as f:
        meta_json = json.load(f)
    
    aw = meta_json.get("artboard_width", 1000)
    ah = meta_json.get("artboard_height", 1000)

    # Step 2: Enrich the layers
    print("\n2. Enriching extracted layers with spatial metadata...")
    extractor = LayerExtractor(artboard_width=aw, artboard_height=ah)
    enriched_layers = extractor.enrich(raw_layers)
    
    print(f"   Success! Enriched {len(enriched_layers)} layers.")

    # Write the enriched metadata out
    enriched_metadata_path = workspace_path / ai_path.stem / "layers" / "enriched_metadata.json"
    
    enriched_output = {
        "source_file": ai_path.name,
        "artboard_width": aw,
        "artboard_height": ah,
        "layers": [asdict(l) for l in enriched_layers]
    }
    
    with open(enriched_metadata_path, 'w') as f:
        json.dump(enriched_output, f, indent=2)

    print(f"\nPhase 1 Complete!")
    print(f"Enriched Data saved to: {enriched_metadata_path}")
    print("Next step would be to pass this enriched data to Phase 2 (Classification).")

if __name__ == "__main__":
    main()
