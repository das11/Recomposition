from PIL import Image
from pathlib import Path

class QARunner:
    """
    Runs automated checks on the final rendered & compressed output file.
    """
    def run(self, file_path: Path, expected_w: int, expected_h: int, max_size_kb: int) -> dict:
        if not file_path.exists():
            return {
                "status": "failed",
                "errors": [f"File missing: {file_path.name}"],
                "warnings": []
            }
            
        errors = []
        warnings = []
        
        # 1. Check file size
        actual_kb = file_path.stat().st_size / 1024
        if actual_kb > max_size_kb:
            errors.append(f"File size {actual_kb:.1f}KB exceeds maximum {max_size_kb}KB")
            
        # 2. Check dimensions
        try:
            img = Image.open(file_path)
            actual_w, actual_h = img.size
            if actual_w != expected_w or actual_h != expected_h:
                errors.append(f"Dimensions {actual_w}x{actual_h} do not match expected {expected_w}x{expected_h}")
                
            # 3. Check for pure white/blank image (render failure)
            # A simple heuristic: if standard deviation of all pixels is very close to 0
            if img.mode != 'RGB':
                img = img.convert('RGB')
            extrema = img.getextrema()
            # extrema is a tuple of (min, max) for each channel: ((Rmin, Rmax), (Gmin, Gmax), (Bmin, Bmax))
            is_blank = all(max_val - min_val < 5 for min_val, max_val in extrema)
            if is_blank:
               errors.append("Image appears to be completely blank/solid color")

        except Exception as e:
            errors.append(f"Failed to read image file: {e}")

        # Evaluate final status
        status = "pass"
        if errors:
            status = "fail"
        elif warnings:
            status = "warn"
            
        return {
            "status": status,
            "errors": errors,
            "warnings": warnings,
            "actual_size_kb": actual_kb,
            "dimensions": f"{actual_w}x{actual_h}" if 'actual_w' in locals() else "unknown"
        }
