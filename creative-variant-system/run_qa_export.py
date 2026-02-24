import argparse
import sys
from pathlib import Path
from optimiser.optimiser import Optimiser
from qa.qa_runner import QARunner
from utils.config_loader import load_variants_from_csv

def main():
    parser = argparse.ArgumentParser(description="Run Phase 5: QA and Optimization loop")
    parser.add_argument("creative_id", type=str, help="The creative folder to process (e.g. 'testfile')")
    parser.add_argument("--config", type=str, default="./config/platform_specs.csv", help="Path to platform_specs.csv")
    parser.add_argument("--platforms", type=str, help="Comma-separated list of platforms to render (e.g. 'Google Demand Gen,Taboola')")
    parser.add_argument("--types", type=str, help="Comma-separated list of creative types to render (e.g. 'Standard,Native')")
    args = parser.parse_args()

    creative_id = args.creative_id
    exports_dir = Path("./exports") / creative_id
    config_path = Path(args.config).resolve()
    
    platforms = [p.strip() for p in args.platforms.split(",")] if args.platforms else None
    types = [t.strip() for t in args.types.split(",")] if args.types else None
    
    print(f"--- Phase 5: Optimization & Automated QA ---")
    print(f"Checking exports in: {exports_dir}\n")
    
    if not exports_dir.exists():
        print(f"Error: No exports found for {creative_id}. Run Phase 4 first.")
        return

    try:
        variants = load_variants_from_csv(config_path, platforms, types)
        if len(variants) == 0:
            print("No variants matched the filter criteria. Exiting.")
            sys.exit(0)
    except Exception as e:
        print(f"Failed to load config: {e}")
        sys.exit(1)
        
    optimiser = Optimiser()
    qa = QARunner()
    
    for var in variants:
        variant_id = var["id"]
        source_png = exports_dir / f"{variant_id}.png"
        target_jpg = exports_dir / f"{variant_id}.jpg"
        
        print(f"Processing: {variant_id}")
        
        if not source_png.exists():
            print(f"  [X] Missing source PNG: {source_png.name}")
            continue
            
        # 1. Optimize (PNG -> target format & size)
        print(f"  [ ] Target size: <= {var['max_kb']}KB")
        opt_result = optimiser.optimise(
            input_png=source_png,
            output_path=target_jpg,
            target_format="jpg",
            max_size_kb=var["max_kb"]
        )
        
        if opt_result["status"] == "ok":
            print(f"  [+] Optimized: {opt_result['file_size_kb']:.1f}KB (Quality: {opt_result['quality']})")
        else:
            print(f"  [!] Optimization flagged: {opt_result['reason']}")
            
        # 2. Run QA
        qa_result = qa.run(
            file_path=target_jpg,
            expected_w=var["w"],
            expected_h=var["h"],
            max_size_kb=var["max_kb"]
        )
        
        if qa_result["status"] == "pass":
            print(f"  [+] QA: PASS (Dimensions: {qa_result['dimensions']})")
        else:
            print(f"  [X] QA: FAIL")
            for err in qa_result["errors"]:
                print(f"      - {err}")
                
        print("-" * 40)
        
    print("\nPhase 5 Complete!")
    print("The system is now fully scaffolded from Ingestion to Export.")

if __name__ == "__main__":
    main()
