import asyncio
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright

class Renderer:
    """
    Takes Jinja template contexts, renders the HTML down to disk, 
    and then drives a headless browser to screenshot the result.
    """
    def __init__(self, templates_dir: str):
        self.env = Environment(loader=FileSystemLoader(templates_dir))
        
    def generate_html(self, template_name: str, context: dict, out_path: Path):
        template = self.env.get_template(f"{template_name}.html.j2")
        html_content = template.render(**context)
        with open(out_path, 'w') as f:
            f.write(html_content)
        return out_path

    async def _capture_screenshot(self, html_path: Path, output_path: Path, width: int, height: int):
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            # Device scale factor 2 or 3 gives us retina/high-res renders if needed, holding at 1 for exact pixel bounds
            page = await browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=1 
            )
            
            # Load local HTML file
            file_url = f"file://{html_path.absolute()}"
            print(f"      -> Navigating to {file_url}")
            try:
                await page.goto(file_url, timeout=5000)
                print(f"      -> Navigation complete!")
            except Exception as e:
                print(f"      -> Navigation timed out or failed: {e}")
            
            # Wait for any potential webfonts or images to load fully
            try:
                await page.wait_for_load_state("networkidle", timeout=1500)
            except Exception:
                pass

            # Capture exactly the bounding box width/height
            await page.screenshot(
                path=str(output_path),
                clip={"x": 0, "y": 0, "width": width, "height": height},
                type="png",
                full_page=False
            )
            await browser.close()

    def render_variant(self, template_name: str, context: dict, output_dir: Path, variant_name: str, debug_mode: bool = False) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Inject debug flag so the template can render inspection CSS
        context["debug_mode"] = debug_mode
        
        # 1. Generate the intermediary HTML
        html_out = output_dir / f"{variant_name}{'_qa' if debug_mode else ''}.html"
        self.generate_html(template_name, context, html_out)
        
        # 2. Render to PNG via Headless Chrome
        png_out = output_dir / f"{variant_name}{'_qa' if debug_mode else ''}.png"
        width = context.get("canvas_width", 1000)
        height = context.get("canvas_height", 1000)
        
        asyncio.run(self._capture_screenshot(html_out, png_out, width, height))
        return png_out
