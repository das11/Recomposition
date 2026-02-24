import csv
from pathlib import Path

def load_variants_from_csv(csv_path: Path, platforms: list = None, types: list = None) -> list:
    """
    Reads the platform_specs.csv and returns a list of dictionaries with 
    variant rendering specifications. 
    
    Filters by specific platforms or types if provided.
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"Configuration CSV not found at {csv_path}")

    variants = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            platform = row['platform'].strip()
            vtype = row['type'].strip()
            width = int(row['width'])
            height = int(row['height'])
            max_kb = int(row['max_size_kb'])
            
            # Apply filters
            if platforms and platform not in platforms:
                continue
            if types and vtype not in types:
                continue
                
            # Create a clean ID for the file system
            clean_platform = platform.lower().replace(" ", "_").replace("(", "").replace(")", "").replace(".", "")
            variant_id = f"{clean_platform}_{vtype.lower().replace(' ', '_')}_{width}x{height}"
            
            # Dynamic archetype logic
            if width == height:
                archetype = "square"
            elif height >= width * 1.5:
                archetype = "skyscraper"
            else:
                archetype = "leaderboard"

            variants.append({
                "id": variant_id,
                "platform": platform,
                "type": vtype,
                "w": width,
                "h": height,
                "max_kb": max_kb,
                "archetype": archetype
            })

    return variants
