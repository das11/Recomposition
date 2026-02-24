# Creative Variant Automation System

Welcome to the **Creative Variant Automation System**. 

This system is an end-to-end, deterministic pipeline designed to take a single master creative file (like an `.ai` file) and automatically generate dozens of perfectly sized, properly compressed advertising variants across multiple platforms (Google Display, Facebook, LinkedIn, Zepto, etc.) **without relying on an Adobe Illustrator server instance**.

## 🏗 System Architecture & Philosophy

The system is built on three core principles:
1. **Headless & Open Source**: Instead of server-side Illustrator, we use PyMuPDF, Playwright, and ImageMagick to parse and render.
2. **Deterministic Layouts**: No AI guessing at render time. An AI heuristic *drafts* a manifest, a human *locks* the manifest, and the rendering engine simply executes the exact math against HTML/CSS archetypes.
3. **Decoupled Pipelines**: The system is split into 6 distinct, independent components. If the rendering engine crashes, the classification engine continues unaffected.

---

## 🧩 The 6 Components (Phases)

### Phase 1: Ingestion & Extraction (`ingestion/`)
**The Slicer**. Parses the `.ai` (PDF-compatible) file to extract vector images and text layers. It calculates bounding boxes, extracts font data, and enriches the raw shapes with spatial metadata (e.g., turning `y: 450` into `position_zone: mid-center`).
* **Key Files:** `ai_parser.py`, `layer_extractor.py`

### Phase 2: Heuristic Classification (`classifier/`)
**The Brain**. Evaluates the enriched metadata against a `rules.yaml` ruleset. If a text layer has font size 40, is located in `top-center`, and is the largest text element, it confidently classifies it as the `headline`. It generates a Draft Manifest JSON.
* **Key Files:** `classifier.py`, `rules.yaml`, `manifest_schema.py`

### Phase 3: Designer UI (`dashboard/`)
**The Control Room**. A Next.js (React) + FastAPI dashboard that visualizes the AI's draft manifest. It allows a human designer to catch misclassifications, reassign layers, and explicitly **"Lock"** the creative for the render queue.
* **Key Files:** `frontend/src/app/page.tsx`, `api/manifest_api.py`, `manifest_store.py`

### Phase 4: Headless Rendering (`renderer/`)
**The Factory**. Takes the Locked Manifest and targets specific layout architectures (like a Leaderboard or a Square). It injects the layers into a Jinja2 HTML layout and uses **Playwright Chromium** to snap a pixel-perfect, lossless PNG.
* **Key Files:** `renderer.py`, `composer.py`, `templates/leaderboard.html.j2`

### Phase 5: QA & Optimization (`optimiser/` & `qa/`)
**The Inspector**. Checks the freshly rendered PNGs. Uses the `Pillow` library to algorithmically compress them down to strict JPEG file size limits (e.g., `< 100KB`). Runs a structural QA sweep to ensure the dimensions are accurate and the image is not blank.
* **Key Files:** `optimiser.py`, `qa_runner.py`

### Phase 6: Metadata & Infrastructure (`config/`)
**The Blueprint**. The `platform_specs.csv` file controls what variants get generated. This was parsed dynamically from a raw spec sheet. When Phase 4 and 5 run, they loop over the specific platforms requested in this CSV.
* **Key Files:** `clean_specs.py`, `config_loader.py`

### Phase 7: Variant Review Dashboard (`dashboard/review/`)
**The Feedback Loop**. A secondary dashboard interface (`/review`) where designers visually review all output images. It provides an interface to approve/reject specific variants and persist human feedback to a local store, facilitating iterative improvements to the layout logic.
* **Key Files:** `feedback_store.py`, `review/page.tsx`

---

## 🌍 Supported Platforms

The system currently encompasses **119 distinct layout/dimension configurations** out of the box, mapped across the following networks:

- **Google Ecosystem**: Google Display, Google Demand Gen, Google Search
- **Meta Ecosystem**: Facebook Leads Ads, Facebook CTW Ads
- **Native & Content Networks**: Taboola, Outbrain/MGID, Colombia, InShorts, TOI, Business Standard
- **Professional & Specialized**: LinkedIn, Truecaller, MyGate, Housing, RCS
- **E-Commerce & Delivery**: Amazon, Zepto
- **Programmatic & Others**: Vertoz, Native Cereone / Yahoo One Native

*(You can limit the renderer to any of these via the `--platforms` CLI flag, e.g., `--platforms "Taboola,LinkedIn"`)*

---

## 🚀 How to Run End-to-End

Ensure your virtual environment is active (the system uses `uv` for package management). We'll process an example file named `testfile.ai`.

### 1. Extract the Layers
```bash
uv run python run_ingestion.py testfile.ai
```
*Outputs raw layers and `enriched_metadata.json` to `workspace/testfile/layers/`*

### 2. Classify the Content
```bash
uv run python run_classification.py workspace/testfile/layers/enriched_metadata.json
```
*Outputs `testfile_draft_manifest.json`*

### 3. Review & Lock (The Dashboard)
```bash
uv run python run_dashboard.py
```
* Open your browser to `http://localhost:3000`
* Review the classifications, ensure no layer is "Unclassified", and click **Lock Manifest**.
* Hit `Ctrl+C` in the terminal to close the servers.

### 4. Render the Variants
You can dynamically target which variants you want to render via CLI flags. The following renders all "Standard" display formats for Google and Facebook.
```bash
uv run python run_renderer.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard"
```
*Outputs high-res `.png` files to `exports/testfile/`*

### 5. Finalize, Compress, and QA
Optimizes the rendered batch against the hard KB limits in `platform_specs.csv`.
```bash
uv run python run_qa_export.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard"
```
*Outputs strict-limit `.jpg` files to `exports/testfile/` and prints a QA digest.*
