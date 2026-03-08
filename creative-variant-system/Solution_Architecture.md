# Solution Architecture: Creative Variant Automation System

> A comprehensive, self-contained reference document for the end-to-end architecture, module internals, service topology, configuration management, and CLI usage of the Creative Variant Automation System.

---

## Table of Contents

1. [Core Architectural Decisions](#1-core-architectural-decisions)
2. [High-Level System Architecture](#2-high-level-system-architecture)
3. [Module-Wise Breakdown](#3-module-wise-breakdown)
   - 3.1 [Phase 1 — Ingestion & Extraction](#31-phase-1--ingestion--extraction-ingestion)
   - 3.2 [Phase 2 — Heuristic Classification](#32-phase-2--heuristic-classification-classifier)
   - 3.3 [Phase 3 — Designer UI Dashboard](#33-phase-3--designer-ui-dashboard-dashboard)
   - 3.4 [Phase 4 — Headless Rendering Engine](#34-phase-4--headless-rendering-engine-renderer)
   - 3.5 [Phase 5 — QA & Optimisation](#35-phase-5--qa--optimisation-optimiser--qa)
   - 3.6 [Phase 6 — Platform Configuration Infrastructure](#36-phase-6--platform-configuration-infrastructure-config--utils)
   - 3.7 [Phase 7 — Variant Review Dashboard](#37-phase-7--variant-review-dashboard-dashboardreview)
   - 3.8 [Phase 8 — Live Layout Editor](#38-phase-8--live-layout-editor-livevarianteditor)
4. [Networking & Service Topology](#4-networking--service-topology)
5. [End-to-End System Flow](#5-end-to-end-system-flow)
6. [Configuration Design & Management](#6-configuration-design--management)
7. [CLI Commands & Flag Reference](#7-cli-commands--flag-reference)

---

## 1. Core Architectural Decisions

| Decision | Rationale |
|---|---|
| **Headless & Open Source Execution** | Instead of requiring a licensed Adobe Illustrator server instance ($$$), the system uses `PyMuPDF` (Apache 2.0) to crack open the PDF-compatible `.ai` envelope and extract images and text with full fidelity. |
| **Deterministic Composition over Generative AI** | No LLM or diffusion model guesses at layouts. A **Heuristic Rules Engine** (`rules.yaml`) deterministically classifies each layer based on spatial positioning, font size, and semantic content. This prevents brand-damaging hallucinations. |
| **Human-in-the-Loop Lock Gate** | The system produces a "Draft Manifest" but **never renders until a human locks it**. This creates an explicit approval checkpoint between classification and rendering. |
| **Playwright as the Render Engine** | Rather than imperatively drawing pixels with Pillow/Cairo, the system composes standard HTML/CSS layouts via Jinja2 templates and uses **Headless Chromium** (Playwright) to screenshot pixel-perfect PNGs. This leverages the browser's native text rendering, anti-aliasing, and CSS layout engine. |
| **Stage Decoupling via JSON Manifests** | Each pipeline phase is a standalone CLI tool. Phases communicate exclusively through JSON files on disk (`workspace/`). If the renderer crashes, the classification state is fully preserved. |
| **Static CSV-Driven Variant Matrix** | The 119 target ad specifications (dimensions, platforms, KB limits) are stored in a single `platform_specs.csv`, not a database. This enables Git-tracked, auditable changes by Ad-Ops teams. |
| **Archetype-Based Layout Selection** | Instead of per-variant layout configuration, three reusable HTML archetypes (`leaderboard`, `square`, `skyscraper`) are selected dynamically based on aspect ratio. This scales to hundreds of variants without per-variant template authoring. |

---

## 2. High-Level System Architecture

```mermaid
graph TD
    A["Master .ai File"] -->|"run_ingestion.py"| B("Phase 1:<br/>Ingestion Slicer")

    subgraph "Data Extraction & Enrichment"
        B -->|"PyMuPDF (fitz)"| C["Extract Vectors,<br/>Fonts & Bounds"]
        C --> D["Enrich with Zones,<br/>Regex Hints &<br/>Normalised Coords"]
    end

    D -->|"enriched_metadata.json"| E("Phase 2:<br/>Classifier")

    subgraph "Heuristic Classification"
        E -->|"rules.yaml"| F["Best-Match<br/>Rule Evaluation"]
        F --> G["Draft Manifest JSON<br/>(per-layer slots +<br/>confidence scores)"]
    end

    subgraph "Phase 3: Designer UI Loop"
        G --> H["FastAPI Backend<br/>:8000"]
        H <-->|"REST API"| I["Next.js Frontend<br/>:3000"]
        I -->|"Human Lock ✓"| J("Locked Manifest JSON")
    end

    subgraph "Phase 4: Headless Renderer"
        J --> K["Composer:<br/>Fractional Grid Math"]
        K -->|"HTML + CSS<br/>Overrides"| L["Jinja2<br/>Template Engine"]
        L --> M["Playwright<br/>Chromium Snapshot"]
    end

    M -->|"Raw .png files"| N("Phase 5:<br/>Optimiser & QA")

    subgraph "Phase 6: Infrastructure"
        O["platform_specs.csv<br/>(119 variants)"] -.->|"Dimensions<br/>& KB limits"| K
        O -.-> N
    end

    N -->|"Pillow iterative<br/>compression"| P[("Final strict-size<br/>JPEGs in exports/")]

    P --> Q("Phase 7:<br/>Review Dashboard")
    Q -->|"Human Feedback"| R["feedback.json"]
    Q -.->|"Launch Editor"| S("Phase 8:<br/>Live Layout Editor")
    S -->|"Drag/Drop Overrides"| T["overrides.json"]
    T -.->|"Re-render with<br/>patches"| K
```

---

## 3. Module-Wise Breakdown

### 3.1. Phase 1 — Ingestion & Extraction (`ingestion/`)

**Purpose:** Acts as the **Slicer**. Cracks the `.ai` file open (which is a PDF envelope) and extracts every visual and textual element into structured, machine-readable data.

**File Map:**

| File | Role |
|---|---|
| `ai_parser.py` | Parses the `.ai` → extracts images (PNG) & text blocks |
| `layer_extractor.py` | Enriches raw layers with normalised coordinates, position zones, & semantic hints |
| `__init__.py` | Re-exports `AIParser` and `LayerExtractor` |

#### Internal Flow Diagram

```mermaid
graph LR
    A[".ai File<br/>(PDF envelope)"] --> B["fitz.open()"]
    B --> C["page.get_images(full=True)"]
    B --> D["page.get_text('dict')"]

    C --> E["Per Image:<br/>• Extract via xref<br/>• Apply smask alpha<br/>• Convert to RGB<br/>• Save as PNG"]
    C --> F["page.get_image_bbox()<br/>→ Bounding Rect"]

    D --> G["Per Text Block:<br/>• Aggregate spans<br/>• Dominant font/size/color<br/>• Bounding box from block.bbox"]

    E --> H["RawLayer(image)"]
    F --> H
    G --> I["RawLayer(text)"]

    H --> J["LayerExtractor.enrich()"]
    I --> J

    J --> K["Per Layer:<br/>• Normalise bounds (0.0–1.0)<br/>• Compute zone (top-right, etc.)<br/>• Regex: currency, regulatory, URL<br/>• Font flags: is_large / is_small<br/>• Spatial hints: dominant_element"]

    K --> L["EnrichedLayer[]"]
    L --> M["enriched_metadata.json"]
```

#### Key Implementation Details

**`AIParser` (`ai_parser.py`):**
- Opens `.ai` files directly with `fitz.open()` — AI files contain a PDF stream that PyMuPDF can read natively.
- **Image Extraction:** Iterates `page.get_images(full=True)`, extracting each by `xref`. If an `smask` (alpha mask) exists, it composites the mask onto the pixmap to preserve transparency. All images are saved as PNG to retain alpha channels.
- **Text Extraction:** Uses `page.get_text("dict")` which returns a structured dictionary of text blocks → lines → spans. For each span, it captures `font`, `size`, and `color`. The dominant font/size/color across all spans in a block is computed via `max(set(...), key=list.count)`.
- **Bounding Boxes:** Image rects come from `page.get_image_bbox(img_name)`. Text bounds come from the block's `bbox` tuple `(x0, y0, x1, y1)`.
- **Output:** Writes `layer_metadata.json` containing artboard dimensions and all `RawLayer` objects.

**`LayerExtractor` (`layer_extractor.py`):**
- **Normalisation:** Converts absolute pixel coordinates to `0.0–1.0` fractions of the artboard (`x/artboard_width`, `y/artboard_height`).
- **Zone Computation (`_compute_zone`):** Divides the canvas into a 3×3 grid using the element's center point:
  - Vertical: `top` (cy < 0.25), `mid` (0.25–0.75), `bottom` (cy > 0.75)
  - Horizontal: `left` (cx < 0.33), `center` (0.33–0.66), `right` (cx > 0.66)
  - Special case: thin horizontal elements (h < 10%, w > 50%) → `bottom-strip` / `top-strip`
- **Semantic Hints:** Elements in `top-right` or `top-left` get `header_region`; `bottom-*` zones get `footer_region`; elements covering >40% of both axes get `dominant_element`.
- **Regex Pattern Matching:** Checks text content against regex arrays for:
  - **Currency:** `₹`, `cr.`, `lakh`, `crore`, `rs.`
  - **Regulatory:** `maharera`, `rera`, `disclaimer`, `pr\d{10,}`, `registration`
  - **URLs:** `https?://` or `www.`

**Data Structures:**

```python
@dataclass
class RawLayer:
    id: str            # "layer_img_001" or "layer_text_003"
    name: str          # "Image_0" or "Text_2"
    layer_type: str    # 'image' | 'text' | 'vector'
    bounds: dict       # {'x', 'y', 'width', 'height'} in absolute pixels
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]
    font_color: Optional[str]  # Hex e.g. "#1a1a1a"
    export_path: str   # Relative path to exported PNG

@dataclass
class EnrichedLayer:
    # ... inherits all RawLayer fields plus:
    normalised_bounds: dict    # {x, y, w, h} as 0.0–1.0
    position_zone: str         # "top-right", "bottom-strip", "mid-center" etc.
    text_char_count: Optional[int]
    text_line_count: Optional[int]
    contains_currency: bool
    contains_regulatory: bool
    contains_url: bool
    is_large_text: bool        # font_size > 30
    is_small_text: bool        # font_size < 14
    hints: List[str]           # ["header_region", "dominant_element"]
```

---

### 3.2. Phase 2 — Heuristic Classification (`classifier/`)

**Purpose:** Acts as the **Brain**. Evaluates enriched metadata against a cascading rule tree to assign each layer a semantic role (logo, headline, CTA, etc.) with a confidence score.

**File Map:**

| File | Role |
|---|---|
| `classifier.py` | Core rule evaluation engine with AND/OR logic |
| `rules.yaml` | Declarative rule definitions for 9 semantic slots |
| `manifest_schema.py` | Pydantic models for `DraftManifest` and `ManifestComponent` |
| `manifest_store.py` | Disk-backed JSON store for reading/writing/locking manifests |

#### Rule Evaluation Flow

```mermaid
graph TD
    A["EnrichedLayer[]"] --> B["Classifier._match_rules()"]

    B --> C{"For each Rule<br/>in rules.yaml"}
    C --> D{"Evaluate ALL<br/>conditions (AND)"}
    D -->|"Each condition<br/>group"| E{"Check constraint<br/>type"}
    E -->|"layer_type"| F["Match against<br/>allowed list"]
    E -->|"normalised_w_min"| G["nb.w >= threshold"]
    E -->|"position_zone"| H["Zone in allowed list"]
    E -->|"is_large_text"| I["Boolean match"]
    E -->|"contains_currency"| J["Boolean match"]
    E -->|"name_contains"| K["Substring search<br/>in layer name"]
    E -->|"OR block"| L["ANY sub-condition<br/>must pass"]
    E -->|"text_char_count_*"| M["Min/Max char<br/>count check"]
    E -->|"hints_contains"| N["Check hints array"]

    D -->|"All pass"| O{"Rule confidence ><br/>current best?"}
    O -->|"Yes"| P["Update best_slot,<br/>best_confidence"]

    P --> Q{"Confidence<br/>Thresholds"}
    Q -->|">= 0.85"| R["status: auto"]
    Q -->|"0.50 – 0.84"| S["status: review"]
    Q -->|"< 0.50"| T["status: unclassified"]

    R --> U["ClassifiedLayer"]
    S --> U
    T --> U
```

#### Rules Configuration (`rules.yaml`)

The system ships with **9 classification rules**, each targeting a specific semantic slot:

| Rule ID | Target Slot | Key Conditions | Confidence |
|---|---|---|---|
| `rule_logo` | `logo` | Image/vector + (name contains "logo"/"brand" OR width < 35% OR positioned in header corners) | 0.95 |
| `rule_hero_image` | `hero_image` | Image + width ≥ 40% + height ≥ 40% (dominant visual) | 0.90 |
| `rule_headline` | `headline` | Text + `is_large_text` (font > 30px) + char count ≤ 80 | 0.88 |
| `rule_price_block` | `price_block` | Text + `contains_currency` (₹, lakh, crore, etc.) | 0.95 |
| `rule_legal` | `legal` | Text + (regulatory OR URL OR small text) + bottom/corner zone | 0.85 |
| `rule_cta` | `cta` | Text + name contains CTA keywords + (short text OR bottom zone) | 0.82 |
| `rule_sub_headline` | `sub_headline` | Text + medium font + char count 20–120 | 0.70 |
| `rule_body_copy` | `body_copy` | Text + char count ≥ 60 + line count ≥ 2 | 0.72 |
| `rule_bg_color` | `bg_color` | Image/vector + covers ≥ 80% of both axes + `dominant_element` hint | 0.80 |

#### Confidence Thresholds

```
CONFIDENCE_THRESHOLD_AUTO = 0.85   →  Auto-assign, no human review needed
CONFIDENCE_THRESHOLD_FLAG = 0.50   →  Flag for human review
Below 0.50                         →  Unclassified — must be manually assigned
```

#### Manifest Schema (Pydantic)

```python
class ManifestComponent(BaseModel):
    layer_id: str
    layer_name: str
    assigned_slot: str        # "headline", "logo", "cta", etc.
    confidence: float
    status: str               # "auto" | "review" | "unclassified" | "decorative"
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]
    font_color: Optional[str]
    export_path: str
    intrinsic_width: int
    intrinsic_height: int

class DraftManifest(BaseModel):
    creative_id: str          # Stem of the source file
    source_file: str          # Original filename
    artboard_width: int
    artboard_height: int
    status: str = "draft"     # "draft" → "locked"
    generated_at: str         # ISO 8601 UTC
    components: List[ManifestComponent]
```

#### ManifestStore (`manifest_store.py`)

A thin disk-backed JSON store that provides CRUD operations on manifest files:

- **`get(creative_id)`** — Reads `workspace/{id}/layers/{id}_draft_manifest.json`
- **`update_component(creative_id, layer_id, update)`** — Patches `assigned_slot` and `status` for a single component, then writes back to disk
- **`lock(creative_id, confirmed_by)`** — Sets `status: "locked"` and records the confirmer
- **`unlock(creative_id)`** — Resets `status: "draft"` and removes `confirmed_by`

---

### 3.3. Phase 3 — Designer UI Dashboard (`dashboard/`)

**Purpose:** Acts as the **Control Room**. Provides a visual web interface for designers to review, correct, and lock the AI's classification before rendering begins.

**File Map:**

| File | Role |
|---|---|
| `api/manifest_api.py` | FastAPI application — all REST endpoints |
| `api/feedback_store.py` | Disk-backed JSON store for variant review feedback |
| `api/overrides_store.py` | Disk-backed JSON store for Live Editor layout patches |
| `frontend/src/app/page.tsx` | Main Classification UI (Next.js React page) |
| `frontend/src/app/review/page.tsx` | Variant Review Grid UI |
| `frontend/src/components/LiveVariantEditor.tsx` | Interactive drag-and-drop layout editor |

#### Dashboard Interaction Flow

```mermaid
sequenceDiagram
    participant D as Designer Browser
    participant N as Next.js (:3000)
    participant F as FastAPI (:8000)
    participant FS as Filesystem (workspace/)

    D->>N: Open localhost:3000
    N->>F: GET /api/manifests/{creative_id}
    F->>FS: Read draft_manifest.json
    FS-->>F: JSON payload
    F-->>N: Manifest + components
    N-->>D: Render layer cards with slots & confidence

    D->>F: PATCH /api/manifests/{id}/components/{layer_id}
    Note right of D: Reassign slot or mark decorative
    F->>FS: Update JSON on disk

    D->>F: POST /api/manifests/{id}/lock
    F->>F: Validate: no "unclassified" components
    F->>FS: Write status: "locked"
    F-->>D: {status: "locked"}
```

#### FastAPI Endpoints Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/manifests/{creative_id}` | Fetch draft or locked manifest |
| `PATCH` | `/api/manifests/{creative_id}/components/{layer_id}` | Update a component's slot assignment or status |
| `POST` | `/api/manifests/{creative_id}/lock` | Lock the manifest (blocks if any component is unclassified) |
| `POST` | `/api/manifests/{creative_id}/unlock` | Unlock a locked manifest for re-editing |
| `GET` | `/api/variants/{creative_id}` | List all rendered variant images with feedback status |
| `POST` | `/api/variants/{creative_id}/{variant_id}/feedback` | Submit approve/reject feedback for a variant |
| `GET` | `/api/variants/{creative_id}/{variant_id}/context` | Fetch the raw Jinja context JSON for the Live Editor |
| `POST` | `/api/variants/{creative_id}/{variant_id}/overrides` | Save manual layout overrides from the Live Editor |
| *Static* | `/api/exports/{path}` | Serves rendered images from `exports/` directory |
| *Static* | `/api/workspace/{path}` | Serves extracted layer images from `workspace/` directory |

#### Frontend Pages

**Main Page (`/`)** — Classification Control Room:
- Displays all extracted layers as interactive cards with thumbnail previews (hover to enlarge)
- Each card shows: layer name, text content or image dimensions, confidence percentage
- Slot selector dropdown with options: `Unknown`, `Logo`, `Hero Image`, `Headline`, `Sub Headline`, `Price Block`, `CTA Button`, `Legal`, `Background`, `Decorative`
- "Mark as Decorative" button (eye-off icon) to exclude layers from rendering
- Status color coding: Green = auto, Amber = review, Red = unclassified, Grey = decorative
- When manifest is locked: all cards become read-only with reduced opacity
- Header shows: source file name, artboard dimensions, manifest status badge
- Navigation to Variant Review page

**Review Page (`/review`)** — Variant QA Grid:
- Responsive grid of rendered variant thumbnails (1–4 columns)
- Per-variant: QA mode toggle (shows bounding box overlays), feedback input, approve/reject buttons
- Live Editor launch button per variant
- Header stats: Pending / Approved / Rejected counts

---

### 3.4. Phase 4 — Headless Rendering Engine (`renderer/`)

**Purpose:** Acts as the **Factory**. Takes the locked manifest and renders pixel-perfect PNGs for every target variant specification using HTML/CSS composition and headless browser screenshots.

**File Map:**

| File | Role |
|---|---|
| `composer.py` | Maps manifest components to archetype layouts with fractional grid math |
| `renderer.py` | Generates HTML via Jinja2 and captures screenshots via Playwright |
| `templates/leaderboard.html.j2` | HTML template for landscape/wide layouts |
| `templates/square.html.j2` | HTML template for 1:1 aspect ratio layouts |
| `templates/skyscraper.html.j2` | HTML template for tall/portrait layouts |

#### Rendering Pipeline

```mermaid
graph TD
    A["Locked Manifest JSON"] --> B["Composer.compose()"]
    C["platform_specs.csv"] --> D["config_loader<br/>load_variants_from_csv()"]
    D --> E{"Dynamic Archetype<br/>Selection"}

    E -->|"w == h"| F["square"]
    E -->|"h >= w × 1.5"| G["skyscraper"]
    E -->|"else"| H["leaderboard"]

    B --> I["Build Jinja Context:<br/>• Text/color values<br/>• Image file:// paths<br/>• Visibility toggles<br/>• Layout {} positions"]

    I --> J["Compute Fractional<br/>Grid Positions"]
    J --> K["Apply User Overrides<br/>(from overrides.json)"]
    K --> L["Generate CSS<br/>Positional Rules"]

    L --> M["Renderer.generate_html()"]
    F --> M
    G --> M
    H --> M
    M -->|"Jinja2 render"| N["Intermediate<br/>HTML file"]

    N --> O["Renderer._capture_screenshot()"]
    O --> P["Playwright Chromium<br/>• Launch headless<br/>• Set viewport to exact WxH<br/>• Navigate to file:// URL<br/>• Wait for networkidle<br/>• Clip screenshot"]
    P --> Q["Output .png"]

    K -->|"debug_mode=True"| R["QA Overlay CSS<br/>(colored borders +<br/>slot labels)"]
    R --> M
```

#### Composer Internals (`composer.py`)

The Composer performs the critical task of translating the abstract manifest into concrete pixel positions for a specific variant size.

**1. Component Lookup:**
- Reads the locked manifest and builds a fast lookup map: `{assigned_slot: component}` (only includes  layers with status `auto`, `locked`, or `review`).

**2. Context Assembly:**
- Extracts text content, font colors, and image paths from relevant slots.
- Image paths are converted to `file://` absolute paths so the headless browser can load them from disk.
- Computes **visibility toggles** based on available canvas space:
  - `sub_headline_visible`: only if height > 250px
  - `price_visible`: only if height > 200px
  - `legal_visible`: only if width ≥ 300px
  - `divider_visible`: only if height > 400px

**3. Fractional Grid Layout:**
Each archetype defines element positions as fractions of the canvas:

```python
# Leaderboard: hero is 60% left, text content stacked on the right
"hero_image": {"x": 0.0, "y": 0.0, "w": 0.6, "h": 1.0},
"headline":   {"x": 0.65, "y": 0.25, "w": 0.3, "h": "auto"},

# Square: hero is top 50%, text content below
"hero_image": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 0.5},
"headline":   {"x": 0.05, "y": 0.55, "w": 0.7, "h": "auto"},

# Skyscraper: hero is top 40%, content stacked vertically below
"hero_image": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 0.4},
"headline":   {"x": 0.1, "y": 0.55, "w": 0.8, "h": "auto"},
```

Fractions are multiplied by the target width/height to produce absolute pixel offsets:
```
layout[slot] = {x: frac.x * width, y: frac.y * height, w: frac.w * width, h: frac.h * height}
```

**4. User Overrides Application:**
If `overrides.json` contains manual layout patches from the Live Editor for a specific variant, they are applied directly to the layout positions. Supported override keys: `x`, `y`, `width`, `height`, `fontSize`, `hidden`.

**5. CSS Generation:**
The final layout dict is translated into absolute CSS rules:
```css
.hero-panel { position: absolute !important; left: 0px !important; top: 0px !important; width: 576px !important; height: 90px !important; }
.headline { position: absolute !important; left: 468px !important; top: 22px !important; width: 216px !important; }
```

#### Renderer Internals (`renderer.py`)

**HTML Generation:**
- Uses Jinja2's `Environment(loader=FileSystemLoader(...))` to load `.html.j2` templates.
- Merges the full context dict (text, paths, CSS, visibility flags, debug_mode) into the template via `template.render(**context)`.

**Screenshot Capture:**
- Launches a **non-persistent** Chromium instance per variant via `playwright.async_api.async_playwright()`.
- Sets the viewport to the exact target pixel dimensions with `device_scale_factor=1` (no retina upscaling).
- Navigates to the rendered HTML via `file://` URL.
- Waits for `networkidle` (images loaded) with a 1500ms timeout.
- Clips the screenshot to exactly `{x: 0, y: 0, width: W, height: H}` to ensure pixel-perfect output.
- Saves as lossless PNG.

**QA Debug Mode:**
When `--include-qa` flag is used, a second render is made with `debug_mode=True` injected into the context. The Jinja template conditionally renders coloured bounding boxes and slot labels:
- `hero_image` → Red border + label
- `logo` → Blue border + label
- `headline` → Yellow dashed outline
- `sub_headline` → Purple dashed outline
- `price_block` → Orange dashed outline
- `cta` → Green dashed outline
- `legal` → Slate dashed outline

#### Jinja2 Template Structure (`templates/*.html.j2`)

All three archetypes share the same template structure:

```html
<!DOCTYPE html>
<html>
<head>
<style>
  /* 1. Reset & Canvas sizing */
  body { width: {{ canvas_width }}px; height: {{ canvas_height }}px; }
  /* 2. Background image (if bg_color slot assigned) */
  /* 3. Hero panel sizing & image injection */
  /* 4. Responsive font sizing (height > 300 → 24px, else 18px) */
  /* 5. QA debug overlays (conditional) */
  /* 6. User override CSS injection: {{ overrides_css }} */
</style>
</head>
<body>
  {% if hero_image_path %}<div class="hero-panel"></div>{% endif %}
  {% if logo_path %}<div class="logo-container"><img .../></div>{% endif %}
  {% if legal_visible and legal_path %}<div class="legal-container">...</div>{% endif %}
  {% if headline_text %}<div class="headline">{{ headline_text }}</div>{% endif %}
  {% if sub_headline_visible %}<div class="sub-headline">...</div>{% endif %}
  {% if price_visible %}<div class="price-block">...</div>{% endif %}
  {% if cta_text %}<div class="cta">{{ cta_text }}</div>{% endif %}
</body>
```

---

### 3.5. Phase 5 — QA & Optimisation (`optimiser/` & `qa/`)

**Purpose:** Acts as the **Inspector**. Compresses rendered PNGs to strict platform file-size limits and validates output dimensions and image integrity.

**File Map:**

| File | Role |
|---|---|
| `optimiser/optimiser.py` | Iterative JPEG compression with quality sweep and resize fallback |
| `qa/qa_runner.py` | Automated dimensional, file-size, and blank-image checks |

#### Optimisation & QA Flow

```mermaid
graph TD
    A["Rendered .png"] --> B["Optimiser.optimise()"]
    B --> C["Convert RGBA → RGB<br/>(JPEG requires no alpha)"]
    C --> D["Quality Sweep Loop"]

    D --> E{"Try quality=90"}
    E -->|"size <= max_kb"| F["✓ Write JPEG"]
    E -->|"too large"| G{"Try quality=85"}
    G -->|"size <= max_kb"| F
    G -->|"too large"| H{"Try 80→75→70→65→60"}
    H -->|"size <= max_kb"| F
    H -->|"all fail"| I["Resize to 90%<br/>dimensions (LANCZOS)"]
    I --> J{"quality=60<br/>size check"}
    J -->|"size <= max_kb"| F
    J -->|"still too large"| K["⚠ Flag: could not<br/>compress below limit"]

    F --> L["QARunner.run()"]
    L --> M{"Check 1:<br/>File size <= max_kb?"}
    L --> N{"Check 2:<br/>Dimensions match<br/>expected WxH?"}
    L --> O{"Check 3:<br/>Image not blank?<br/>(channel extrema > 5)"}

    M -->|"fail"| P["Error: size exceeded"]
    N -->|"fail"| Q["Error: dimension mismatch"]
    O -->|"fail"| R["Error: blank/solid image"]
    M & N & O -->|"all pass"| S["✓ QA: PASS"]
```

#### Optimiser Details

The `Optimiser._compress_to_target()` method implements a **progressive quality sweep**:

1. **Quality Ladder:** `[90, 85, 80, 75, 70, 65, 60]` — iterates from highest quality to lowest.
2. **In-Memory Buffering:** Each quality level is saved to a `BytesIO` buffer, not to disk, for speed.
3. **JPEG-specific:** Sets `optimize=True` for Huffman table optimisation.
4. **Last Resort Resize:** If quality 60 still exceeds the KB limit, the image is physically downscaled by 10% using `LANCZOS` resampling, then saved at quality 60.
5. **Returns:** `{status, file_size_kb, quality}` or a flag with the smallest achieved size.

#### QA Runner Details

`QARunner.run()` performs three automated checks:

1. **File Size:** `file.stat().st_size / 1024` must be ≤ `max_size_kb`.
2. **Dimensions:** `Image.open().size` must exactly match `(expected_w, expected_h)`.
3. **Blank Image Detection:** Uses `img.getextrema()` which returns `(min, max)` per RGB channel. If `max - min < 5` for all channels, the image is flagged as blank/solid (indicates a render failure).

Returns: `{status: "pass"|"fail"|"warn", errors: [...], warnings: [...], actual_size_kb, dimensions}`

---

### 3.6. Phase 6 — Platform Configuration Infrastructure (`config/` & `utils/`)

**Purpose:** Acts as the **Blueprint**. Defines what variants exist, their dimensions, and their constraints. Provides the dynamic archetype selection logic.

**File Map:**

| File | Role |
|---|---|
| `config/platform_specs.csv` | Master variant specification matrix (119 entries) |
| `utils/config_loader.py` | CSV parser with CLI filtering and archetype assignment |

#### Config Loader Logic

```mermaid
graph TD
    A["platform_specs.csv"] --> B["csv.DictReader()"]
    B --> C["Per Row:<br/>platform, type,<br/>width, height, max_size_kb"]

    C --> D{"--platforms filter?"}
    D -->|"not in list"| E["Skip"]
    D -->|"pass"| F{"--types filter?"}
    F -->|"not in list"| E
    F -->|"pass"| G["Generate variant_id:<br/>platform_type_WxH"]

    G --> H{"Archetype Selection"}
    H -->|"w == h"| I["square"]
    H -->|"h >= w × 1.5"| J["skyscraper"]
    H -->|"else"| K["leaderboard"]

    I & J & K --> L["Append to variants[]"]
```

**Variant ID Generation:**
```
platform_name → lowercase, spaces→underscores, strip special chars
variant_id = "{clean_platform}_{type}_{width}x{height}"

Example: "Google Display" + "Standard" + 300x250
       → "google_display_standard_300x250"
```

**Supported Platforms (20 networks, 119 specs):**

| Category | Platforms |
|---|---|
| Google Ecosystem | Google Display, Google Demand Gen, Google Search |
| Meta Ecosystem | Facebook Leads Ads, Facebook CTW Ads |
| Native & Content | Taboola, MGID, Colombia, InShorts, TOI, Business Standard |
| Professional | LinkedIn, Truecaller, MyGate, Housing, RCS |
| E-Commerce | Amazon, Zepto |
| Programmatic | Vertoz, Native Cereone / Yahoo One Native |

**File Size Limits by Platform:**
- **Strictest:** TOI at **40 KB** max
- **Moderate:** Business Standard, MyGate, LinkedIn at **100 KB** max
- **Relaxed:** Google Demand Gen, Facebook, Amazon, Zepto at **200 KB** max

---

### 3.7. Phase 7 — Variant Review Dashboard (`dashboard/review/`)

**Purpose:** Acts as the **Feedback Loop**. A secondary dashboard view where designers visually review all output images and approve or reject individual variants.

#### Review Flow

```mermaid
sequenceDiagram
    participant D as Designer
    participant N as Next.js (/review)
    participant F as FastAPI (:8000)
    participant FS as exports/

    D->>N: Navigate to /review
    N->>F: GET /api/variants/{creative_id}
    F->>FS: Scan exports/{id}/ for .png/.jpg
    F->>FS: Read feedback.json
    F-->>N: variants[] with URLs + feedback status
    N-->>D: Render variant grid

    D->>D: Toggle "QA Mode" on a card
    Note right of D: Switches image src<br/>from .png to _qa.png

    D->>F: POST /api/variants/{id}/{variant_id}/feedback
    Note right of D: {status: "approved", comment: "..."}
    F->>FS: Write to feedback.json
    F-->>D: {status: "success"}
```

**Feedback Store** (`feedback_store.py`):
- Persists feedback as `exports/{creative_id}/feedback.json`
- Schema: `{variant_id: {status: "approved"|"rejected"|"pending", comment: "..."}}`
- Per-variant feedback with designer comments

---

### 3.8. Phase 8 — Live Layout Editor (`LiveVariantEditor.tsx`)

**Purpose:** A **WYSIWYG drag-and-drop editor** that lets designers visually fine-tune component positions for a specific variant. Saved overrides are injected back into the Composer's CSS pipeline.

#### Live Editor Architecture

```mermaid
graph TD
    A["Designer clicks<br/>'Live Editor' on a variant"] --> B["Fetch GET /api/variants/{id}/{variant}/context"]
    B --> C["Receive:<br/>• Jinja context dict<br/>• Existing overrides"]

    C --> D["React Canvas<br/>(exact WxH of variant)"]

    D --> E["Render layers using react-rnd:<br/>• Hero Image (draggable + resizable)<br/>• Logo (draggable + resizable)<br/>• Headline (draggable + resizable + font A+/A-)<br/>• Sub Headline (same)<br/>• Price Block (same)<br/>• CTA (same)<br/>• Legal (same)"]

    E --> F["Per-Layer Interactions:<br/>• Drag → updates x, y<br/>• Resize → updates width, height<br/>• A+/A- → adjusts fontSize<br/>• ✕ button → sets hidden: true"]

    F --> G["Override State Dict:<br/>{slot: {x, y, width, height,<br/>fontSize, hidden}}"]

    G --> H["Click 'Save Layout Patch'"]
    H --> I["POST /api/variants/{id}/{variant}/overrides"]
    I --> J["overrides.json on disk"]

    J -.->|"Next render run"| K["Composer reads overrides<br/>→ applies to layout grid<br/>→ injects into CSS"]
```

**Key Technical Details:**
- Uses the **`react-rnd`** library for drag-and-resize handles on each element.
- The editor canvas exactly replicates the target variant dimensions (e.g. 728×90 for a leaderboard).
- Image paths from `file://` are converted to `/api/workspace/...` relative paths via the backend context endpoint, so the browser can load them through the FastAPI static file mount.
- **Ad-blocker detection:** If `fetch()` to the context endpoint fails (ad-blockers block URLs containing `google_display` or `160x600`), a user-friendly error message is shown asking to whitelist `localhost:3000`.
- On subsequent render runs, the `Composer` reads `overrides.json` and applies the patches directly to the fractional layout positions, then generates updated CSS.

---

## 4. Networking & Service Topology

The system operates primarily as a set of **offline CLI pipelines**. Active networking is only required during **Phase 3, 7, and 8** (the dashboard).

#### Service Topology Diagram

```mermaid
graph LR
    subgraph "Host Machine"
        subgraph "Python Process (run_dashboard.py)"
            A["subprocess.Popen<br/>uvicorn (:8000)"]
            B["subprocess.Popen<br/>npm run dev (:3000)"]
        end

        A -->|"CORS: localhost:3000"| C["FastAPI App<br/>manifest_api:app"]

        C -->|"StaticFiles mount"| D["/api/exports/ → ./exports/"]
        C -->|"StaticFiles mount"| E["/api/workspace/ → ./workspace/"]
        C -->|"JSON REST"| F["ManifestStore<br/>FeedbackStore<br/>OverridesStore"]

        B --> G["Next.js Dev Server"]
        G -->|"Client-side fetch()<br/>to localhost:8000"| C
    end

    H["Designer Browser"] -->|"http://localhost:3000"| G
    H -->|"Image assets via<br/>localhost:8000/api/*"| C
```

#### Port Allocation

| Port | Service | Protocol | Purpose |
|---|---|---|---|
| `:3000` | Next.js Dev Server | HTTP | Serves the React frontend SPA |
| `:8000` | Uvicorn (FastAPI) | HTTP | REST API + static file serving |

#### CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Only the Next.js origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

#### Process Management

`run_dashboard.py` orchestrates both servers as child processes:
1. **FastAPI Backend:** Launched with `uv run uvicorn dashboard.api.manifest_api:app --port 8000 --reload`
2. **Next.js Frontend:** Launched with `npm run dev` in `dashboard/frontend/`
3. Both are started in **new process session groups** (`start_new_session=True`)
4. On `Ctrl+C`, a `SIGINT` handler sends `SIGTERM` to both process groups via `os.killpg()`

#### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `WORKSPACE_PATH` | `./workspace` | Root directory for extracted layers and manifests |
| `EXPORTS_PATH` | `./exports` | Root directory for rendered outputs |
| `PYTHONPATH` | Project root | Ensures module imports resolve correctly |

---

## 5. End-to-End System Flow

```mermaid
graph TD
    A["1. Designer drops<br/>testfile.ai"] --> B["2. run_ingestion.py"]
    B --> C["PyMuPDF extracts<br/>images + text blocks"]
    C --> D["LayerExtractor enriches<br/>with zones & hints"]
    D --> E["workspace/testfile/layers/<br/>• layer_img_*.png<br/>• enriched_metadata.json"]

    E --> F["3. run_classification.py"]
    F --> G["rules.yaml evaluation<br/>per enriched layer"]
    G --> H["workspace/testfile/layers/<br/>testfile_draft_manifest.json"]

    H --> I["4. run_dashboard.py"]
    I --> J["Designer reviews<br/>on localhost:3000"]
    J --> K{"All layers<br/>classified?"}
    K -->|"No"| L["Reassign via<br/>dropdown / decorative"]
    L --> K
    K -->|"Yes"| M["Click Lock Manifest"]

    M --> N["5. run_renderer.py"]
    N --> O["Load platform_specs.csv<br/>+ filter by --platforms/--types"]
    O --> P["For each variant:<br/>1. Composer builds context<br/>2. Jinja renders HTML<br/>3. Playwright takes screenshot"]
    P --> Q["exports/testfile/<br/>• variant_id.png<br/>• variant_id_context.json"]

    Q --> R["6. run_qa_export.py"]
    R --> S["For each PNG:<br/>1. Optimiser compresses to JPEG<br/>2. QA checks dims + size + blank"]
    S --> T["exports/testfile/<br/>• variant_id.jpg<br/>• QA digest printed"]

    T --> U["7. Review Dashboard<br/>/review page"]
    U --> V["Designer approves<br/>or rejects each variant"]
    V --> W{"Rejected<br/>variants?"}
    W -->|"Yes"| X["Open Live Editor<br/>→ drag/resize/hide layers<br/>→ save overrides"]
    X --> Y["Re-run renderer<br/>with --include-qa"]
    Y --> P
    W -->|"No"| Z["✓ Final delivery<br/>batch ready"]
```

#### Detailed Phase-by-Phase Walkthrough

1. **Upload:** The designer places a `.ai` file (e.g. `testfile.ai`) in the project root or a known path.

2. **Extraction (`run_ingestion.py`):** PyMuPDF opens the PDF envelope. Image xrefs are extracted with alpha masks composited. Text blocks are parsed for font metadata. The `LayerExtractor` computes normalised coordinates (0.0–1.0 of artboard), classifies spatial zones (`top-right`, `bottom-strip`, `mid-center`), and runs regex patterns for currency symbols, regulatory text, and URLs. Output: `workspace/{stem}/layers/enriched_metadata.json`.

3. **Classification (`run_classification.py`):** Each enriched layer is evaluated against all 9 rules in `rules.yaml`. The highest-confidence matching rule wins. Layers scoring ≥ 0.85 are auto-assigned; 0.50–0.84 are flagged for review; below 0.50 are unclassified. Output: `{stem}_draft_manifest.json`.

4. **Human Review (`run_dashboard.py`):** Two servers spin up. The designer opens the browser, sees every component card with its predicted slot and confidence. They can  reassign slots, mark irrelevant layers as "decorative", and only proceed by clicking "Lock Manifest" (which fails if any layer remains unclassified).

5. **Rendering (`run_renderer.py`):** The config loader reads `platform_specs.csv`, applies `--platforms`/`--types` filters. For each target variant, the `Composer` reads the locked manifest, builds a Jinja context with absolute CSS positions, and the `Renderer` generates an HTML file then screenshots it using Playwright Chromium. Per-variant `_context.json` files are also saved for the Live Editor.

6. **Optimisation & QA (`run_qa_export.py`):** Each PNG is compressed to JPEG with a progressive quality sweep (90→60). If still over the KB limit, the image is physically resized. The QA runner validates dimensions match, file size is within limits, and the image isn't blank.

7. **Review & Iteration:** Designers visit `/review` to approve or reject individual variants. Rejected variants can be opened in the Live Editor for drag-and-drop repositioning. Saved overrides are consumed by the Composer on the next render run, closing the feedback loop.

---

## 6. Configuration Design & Management

The system deliberately avoids databases in favor of **file-based, Git-trackable configuration**.

### 6.1. `config/platform_specs.csv`

The single source of truth for the entire variant matrix:

```csv
platform,type,width,height,max_size_kb
Google Demand Gen,Standard,960,1200,200
Facebook Leads Ads,Standard,1080,1080,200
TOI,Standard,300,250,40
...
```

- **Columns:** `platform` (network name), `type` (Standard/Native/Logo), `width` (px), `height` (px), `max_size_kb` (hard ceiling)
- **119 entries** across 20 ad networks
- Adding a new variant = adding one CSV row; no code changes required

### 6.2. `classifier/rules.yaml`

Declarative classification rules that control how extracted layers are assigned semantic slots:

```yaml
rules:
  - id: rule_headline
    slot: headline
    conditions:
      - layer_type: text
      - is_large_text: true
      - text_char_count_max: 80
    confidence: 0.88
```

- **9 rules** covering: logo, hero_image, headline, price_block, legal, cta, sub_headline, body_copy, bg_color
- Each rule supports **AND conditions** (all must pass) with optional **OR sub-blocks** (at least one must pass)
- Tuning classification = editing YAML thresholds; no code changes required

### 6.3. Manifest JSON (`workspace/{id}/layers/{id}_draft_manifest.json`)

The state document for a single creative job:

```json
{
  "creative_id": "testfile",
  "source_file": "testfile.ai",
  "artboard_width": 1000,
  "artboard_height": 1200,
  "status": "draft",              // or "locked"
  "confirmed_by": "Designer 1",   // only when locked
  "generated_at": "2026-02-26T10:00:00Z",
  "components": [
    {
      "layer_id": "layer_img_001",
      "assigned_slot": "hero_image",
      "confidence": 0.90,
      "status": "auto",
      "export_path": "workspace/testfile/layers/layer_img_001.png",
      "intrinsic_width": 800,
      "intrinsic_height": 600
    }
  ]
}
```

### 6.4. `exports/{id}/feedback.json`

Persists human review decisions:

```json
{
  "google_display_standard_300x250": {
    "status": "approved",
    "comment": "Looks good"
  },
  "toi_standard_300x250": {
    "status": "rejected",
    "comment": "Headline is clipped"
  }
}
```

### 6.5. `exports/{id}/overrides.json`

Persists per-variant layout patches from the Live Editor:

```json
{
  "google_display_standard_300x250": {
    "headline": {"x": 180, "y": 30, "fontSize": 20},
    "logo": {"x": 250, "y": 5, "width": "40px", "height": "40px"},
    "sub_headline": {"hidden": true}
  }
}
```

### 6.6. `pyproject.toml`

Project metadata and dependency management via `uv`:

| Dependency | Version | Purpose |
|---|---|---|
| `fastapi` | ≥ 0.128.8 | REST API framework |
| `uvicorn` | ≥ 0.39.0 | ASGI server |
| `jinja2` | ≥ 3.1.6 | HTML template rendering |
| `playwright` | ≥ 1.58.0 | Headless Chromium screenshots |
| `pymupdf` | ≥ 1.26.5 | PDF/AI file parsing |
| `pillow` | ≥ 11.3.0 | Image compression and QA |
| `pydantic` | ≥ 2.12.5 | Data validation and schemas |
| `pyyaml` | ≥ 6.0.3 | Rules YAML parsing |

---

## 7. CLI Commands & Flag Reference

All commands use `uv run python` for the managed virtual environment.

### Phase 1: Ingestion

```bash
uv run python run_ingestion.py <ai_file> [OPTIONS]
```

| Argument | Type | Required | Default | Description |
|---|---|---|---|---|
| `ai_file` | Positional | ✅ | — | Path to the `.ai` file to parse |
| `--workspace` | Option | ❌ | `./workspace` | Root workspace directory for extracted layers |

**Output:** `workspace/{stem}/layers/enriched_metadata.json` + individual `layer_*.png` files

---

### Phase 2: Classification

```bash
uv run python run_classification.py <metadata_file> [OPTIONS]
```

| Argument | Type | Required | Default | Description |
|---|---|---|---|---|
| `metadata_file` | Positional | ✅ | — | Path to `enriched_metadata.json` from Phase 1 |
| `--rules` | Option | ❌ | `./classifier/rules.yaml` | Path to the classification rules file |

**Output:** `workspace/{stem}/layers/{stem}_draft_manifest.json`

---

### Phase 3: Dashboard

```bash
uv run python run_dashboard.py
```

No flags. Starts both servers:
- **FastAPI** on `http://localhost:8000`
- **Next.js** on `http://localhost:3000`

Press `Ctrl+C` to terminate both.

---

### Phase 4: Rendering

```bash
uv run python run_renderer.py <creative_id> [OPTIONS]
```

| Argument | Type | Required | Default | Description |
|---|---|---|---|---|
| `creative_id` | Positional | ✅ | — | The creative folder name (e.g. `testfile`) |
| `--workspace` | Option | ❌ | `./workspace` | Root workspace directory |
| `--config` | Option | ❌ | `./config/platform_specs.csv` | Path to the platform specs CSV |
| `--platforms` | Option | ❌ | All platforms | Comma-separated platform filter (e.g. `"Google Display,Taboola"`) |
| `--types` | Option | ❌ | All types | Comma-separated type filter (e.g. `"Standard,Native"`) |
| `--include-qa` | Flag | ❌ | `false` | Generate additional `_qa.png` variants with diagnostic bounding boxes |

**Output:** `exports/{creative_id}/{variant_id}.png` (+ `_qa.png` if flagged) + `{variant_id}_context.json`

**Examples:**
```bash
# Render only Google and Facebook standard variants
uv run python run_renderer.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard"

# Render everything with QA overlays
uv run python run_renderer.py testfile --include-qa

# Render a single platform
uv run python run_renderer.py testfile --platforms "Taboola"
```

---

### Phase 5: QA & Optimisation

```bash
uv run python run_qa_export.py <creative_id> [OPTIONS]
```

| Argument | Type | Required | Default | Description |
|---|---|---|---|---|
| `creative_id` | Positional | ✅ | — | The creative folder name (e.g. `testfile`) |
| `--config` | Option | ❌ | `./config/platform_specs.csv` | Path to the platform specs CSV |
| `--platforms` | Option | ❌ | All platforms | Comma-separated platform filter |
| `--types` | Option | ❌ | All types | Comma-separated type filter |

**Output:** `exports/{creative_id}/{variant_id}.jpg` + QA digest printed to stdout

**Example:**
```bash
uv run python run_qa_export.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard"
```

---

### Full End-to-End Example

```bash
# 1. Extract layers from the AI file
uv run python run_ingestion.py testfile.ai

# 2. Classify the extracted layers
uv run python run_classification.py workspace/testfile/layers/enriched_metadata.json

# 3. Launch the dashboard, review classifications, and lock
uv run python run_dashboard.py
# → Open http://localhost:3000, review, lock manifest, then Ctrl+C

# 4. Render all Google & Facebook variants with QA overlays
uv run python run_renderer.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard" \
  --include-qa

# 5. Compress and validate the rendered output
uv run python run_qa_export.py testfile \
  --platforms "Google Display,Facebook Leads Ads" \
  --types "Standard"

# 6. Review outputs at http://localhost:3000/review (restart dashboard if stopped)
```
