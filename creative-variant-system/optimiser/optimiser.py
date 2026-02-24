from PIL import Image
import io
from pathlib import Path

class Optimiser:
    """
    Compresses raw PNG renders into target JPG formats with strict file size limits.
    Uses quality sweep downboxing.
    """
    def optimise(self, input_png: Path, output_path: Path,
                 target_format: str, max_size_kb: int) -> dict:

        if not input_png.exists():
            return {"status": "error", "reason": f"Input file missing: {input_png}"}

        img = Image.open(input_png)

        if target_format == "jpg":
             # Convert RGBA to RGB (removes alpha channel before saving as JPEG)
            img = img.convert("RGB")

        result = self._compress_to_target(img, target_format, max_size_kb)

        if result["success"]:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(result["data"])
            return {"status": "ok", "file_size_kb": result["size_kb"], "quality": result["quality"]}
        else:
            return {"status": "flag", "reason": f"Could not compress below {max_size_kb}KB. Smallest was {result['size_kb']:.1f}KB.", "file_size_kb": result["size_kb"]}

    def _compress_to_target(self, img: Image.Image, fmt: str, max_kb: int) -> dict:
        for quality in [90, 85, 80, 75, 70, 65, 60]:
            buffer = io.BytesIO()
            save_kwargs = {"format": "JPEG" if fmt == "jpg" else "PNG"}
            if fmt == "jpg":
                save_kwargs["quality"] = quality
                save_kwargs["optimize"] = True
            img.save(buffer, **save_kwargs)
            size_kb = len(buffer.getvalue()) / 1024
            if size_kb <= max_kb:
                return {"success": True, "data": buffer.getvalue(), "size_kb": size_kb, "quality": quality}

        # Last resort — heavy scale down 90% dimension
        w, h = img.size
        img_small = img.resize((int(w * 0.9), int(h * 0.9)), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        img_small.save(buffer, format="JPEG", quality=60, optimize=True)
        size_kb = len(buffer.getvalue()) / 1024
        return {"success": size_kb <= max_kb, "data": buffer.getvalue(), "size_kb": size_kb, "quality": 60, "resized": True}
