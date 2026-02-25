import argparse
import sys
from pathlib import Path
from renderer.composer import Composer
from renderer.renderer import Renderer
from utils.config_loader import load_variants_from_csv

def main():
    parser = argparse.ArgumentParser(description="Run Phase 4: CSS/HTML Headless Rendering queue")
    parser.add_argument("creative_id", type=str, help="The creative folder to render (e.g. 'testfile')")
    parser.add_argument("--workspace", type=str, default="./workspace", help="Path to workspace directory")
    parser.add_argument("--config", type=str, default="./config/platform_specs.csv", help="Path to platform_specs.csv")
    parser.add_argument("--platforms", type=str, help="Comma-separated list of platforms to render (e.g. 'Google Demand Gen,Taboola')")
    parser.add_argument("--types", type=str, help="Comma-separated list of creative types to render (e.g. 'Standard,Native')")
    parser.add_argument("--include-qa", action="store_true", help="Also generate an annotated _qa.png variant with bounding boxes")
    args = parser.parse_args()

    creative_id = args.creative_id
    workspace_path = Path(args.workspace).resolve()
    config_path = Path(args.config).resolve()
    
    platforms = [p.strip() for p in args.platforms.split(",")] if args.platforms else None
    types = [t.strip() for t in args.types.split(",")] if args.types else None

    print(f"--- Phase 4: Headless Rendering Engine ---")
    print(f"Creative ID: {creative_id}")
    
    # Load Variants from Standardized CSV
    try:
        variants = load_variants_from_csv(config_path, platforms, types)
        print(f"Loaded {len(variants)} target specifications from {config_path.name}")
        if len(variants) == 0:
            print("No variants matched the filter criteria. Exiting.")
            sys.exit(0)
    except Exception as e:
        print(f"Failed to load config: {e}")
        sys.exit(1)
    
    # 1. Compose the Layouts from the Locked Manifest
    print("\n1. Composing layouts from locked manifest...")
    try:
        composer = Composer(workspace_path=str(workspace_path))
        
        # Load any manual Layout Live Editor overrides
        from dashboard.api.overrides_store import OverridesStore
        overrides_store = OverridesStore()
        
        contexts = {}
        for var in variants:
            var_overrides = overrides_store.get_variant(creative_id, var["id"])
            
            ctx = composer.compose(
                creative_id=creative_id,
                variant_id=var["id"],
                width=var["w"],
                height=var["h"],
                archetype_name=var["archetype"],
                overrides=var_overrides
            )
            contexts[var["id"]] = ctx
            print(f"   [+] Mapped component layout for {var['id']} ({var['w']}x{var['h']})")
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Failed to compose layouts: {e}")
        print("Note: Did you lock the manifest in the Phase 3 Dashboard?")
        sys.exit(1)

    # 2. Render to PNG via Playwright
    print("\n2. Booting Headless Browser to snapshot layouts...")
    try:
        renderer = Renderer(templates_dir="./renderer/templates")
        
        # Output directory for the final assets
        export_dir = Path("./exports") / creative_id
        export_dir.mkdir(parents=True, exist_ok=True)
        
        for var in variants:
            context = contexts[var["id"]]
            print(f"   [ ] Rendering template '{var['archetype']}' for {var['id']}...")
            
            # Save raw context for the Phase 8 Live Editor
            context_out = export_dir / f"{var['id']}_context.json"
            with open(context_out, 'w') as f:
                import json
                json.dump(context, f, indent=2)
            
            output_png = renderer.render_variant(
                template_name=var["archetype"],
                context=context,
                output_dir=export_dir,
                variant_name=var["id"]
            )
            
            if args.include_qa:
                qa_png = renderer.render_variant(
                    template_name=var["archetype"],
                    context=context,
                    output_dir=export_dir,
                    variant_name=var["id"],
                    debug_mode=True
                )
                print(f"   [+] Generated QA overlay -> {qa_png}")

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Render failed: {e}")
        sys.exit(1)
        
    print("\nPhase 4 Complete!")
    print(f"Check your output renders in {export_dir.absolute()}")

if __name__ == "__main__":
    main()
