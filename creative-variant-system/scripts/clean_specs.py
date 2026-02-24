import csv
from pathlib import Path
import re

def clean_size_string(size_str):
    """Extract max kb from strings like '200kb', 'Under 100 KB', '<10 MB', '75'."""
    size_str = size_str.lower().strip()
    if not size_str:
        return 200 # Default if missing
        
    if 'mb' in size_str:
        matches = re.findall(r'\d+', size_str)
        if matches:
            return int(matches[0]) * 1024
    else:
        matches = re.findall(r'\d+', size_str)
        if matches:
            return int(matches[-1]) # e.g., '100' in 'under 100 kb'
            
    return 200

def parse_dimensions(dim_str):
    """Extract width x height from '1200x628', '343.73x172', '1200 X1500'."""
    dim_str = dim_str.lower().replace(' ', '')
    matches = re.findall(r'(\d+(?:\.\d+)?)[x\*](\d+(?:\.\d+)?)', dim_str)
    if matches:
        return int(float(matches[0][0])), int(float(matches[0][1]))
    return None, None

def main():
    base_dir = Path(__file__).parent.parent.parent
    input_csv = base_dir / "Creative Sizes 5th Avenue(Sheet1).csv"
    output_csv = base_dir / "creative-variant-system" / "config" / "platform_specs.csv"
    
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    
    master_specs = []
    
    current_network = "Unknown"
    
    with open(input_csv, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader, None) # Skip header
        
        for row in reader:
            if not row or not any(row):
                continue
                
            network_col = row[0].strip()
            if network_col:
                current_network = network_col
                
            if len(row) < 4:
                continue
                
            creative_type = row[1].strip()
            raw_dim = row[3].strip() if row[3].strip() else row[2].strip()
            size_kb_str = row[4].strip() if len(row) > 4 else ""
            
            # Skip video or open file formats since our system generates image variants
            if "video" in raw_dim.lower() or "video" in creative_type.lower() or "open file" in creative_type.lower():
                continue
            
            # Additional skip logic for rows without dimensions
            if not raw_dim or raw_dim == "Specs sheet" or "circular" in raw_dim.lower():
                continue

            width, height = parse_dimensions(raw_dim)
            if not width or not height:
                continue
                
            max_kb = clean_size_string(size_kb_str)
            
            # Clean up types a bit
            ctype = "Standard"
            if "native" in creative_type.lower() and "non" not in creative_type.lower():
                ctype = "Native"
            elif "logo" in creative_type.lower():
                ctype = "Logo"
            elif "pure image" in creative_type.lower():
                ctype = "Pure Image"

            master_specs.append({
                "platform": current_network,
                "type": ctype,
                "width": width,
                "height": height,
                "max_size_kb": max_kb
            })
            
    # Write cleanly 
    with open(output_csv, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=["platform", "type", "width", "height", "max_size_kb"])
        writer.writeheader()
        writer.writerows(master_specs)
        
    print(f"Successfully cleaned and extracted {len(master_specs)} valid image variants.")
    print(f"Saved to: {output_csv.absolute()}")

if __name__ == "__main__":
    main()
