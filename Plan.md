# Creative Variant Automation System — End-to-End Implementation

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Repository & Project Structure](#2-repository--project-structure)
3. [Component 1 — AI File Ingestion](#3-component-1--ai-file-ingestion)
4. [Component 2 — Layer Extraction Pipeline](#4-component-2--layer-extraction-pipeline)
5. [Component 3 — Draft Manifest Generator](#5-component-3--draft-manifest-generator)
6. [Component 4 — Designer Confirmation UI](#6-component-4--designer-confirmation-ui)
7. [Component 5 — Slot Schema & Platform Config](#7-component-5--slot-schema--platform-config)
8. [Component 6 — Layout Composer](#8-component-6--layout-composer)
9. [Component 7 — HTML/CSS Rendering Engine](#9-component-7--htmlcss-rendering-engine)
10. [Component 8 — Image Optimiser & Exporter](#10-component-8--image-optimiser--exporter)
11. [Component 9 — QA & Review Dashboard](#11-component-9--qa--review-dashboard)
12. [Component 10 — Orchestration Layer](#12-component-10--orchestration-layer)
13. [Database Schema](#13-database-schema)
14. [End-to-End Data Flow](#14-end-to-end-data-flow)
15. [Error Handling Strategy](#15-error-handling-strategy)
16. [Tech Stack Summary](#16-tech-stack-summary)
17. [Phased Build Plan](#17-phased-build-plan)

---

## 1. System Overview

### What This System Does

This system takes an Adobe Illustrator `.ai` file as input and automatically produces all required creative variants across every platform and dimension defined in the client's specification sheet — without a designer manually resizing or recomposing each one.

The core design principle is **manifest-driven determinism**. Every creative goes through a one-time human classification step that produces a locked manifest. All downstream variant generation is purely mechanical — no guesswork, no re-classification, fully reproducible.

### High-Level Flow

```
[.ai File] 
    → [Ingestion & Layer Extraction]
    → [Auto-Classification + Draft Manifest]
    → [Designer Confirms Manifest]  ← single human touchpoint
    → [Manifest Locked]
    → [Layout Composer resolves all variants]
    → [HTML/CSS Renderer produces each variant]
    → [Optimiser meets file size constraints]
    → [QA Dashboard for spot-check & approval]
    → [Export Package organised by platform]
```

### What It Does NOT Do

- It does not modify or write back to the `.ai` source file
- It does not reclassify layers on each run — classification is done once and locked
- It does not auto-approve output — a human reviews before final export
- It does not handle video variants (flagged for separate pipeline)

---

## 2. Repository & Project Structure

```
creative-variant-system/
│
├── ingestion/                   # AI file parsing and layer extraction
│   ├── ai_parser.py             # Reads .ai file structure
│   ├── layer_extractor.py       # Exports layers as SVG + raster
│   ├── font_collector.py        # Captures font names, sizes, weights
│   └── extendscript/
│       └── export_layers.jsx    # Illustrator ExtendScript for layer export
│
├── classifier/                  # Auto-classification of extracted layers
│   ├── classifier.py            # Main classification logic
│   ├── rules.yaml               # Rule definitions for classification
│   └── confidence_scorer.py     # Scores each classification
│
├── manifest/                    # Manifest generation and management
│   ├── manifest_generator.py    # Builds draft manifest from classified layers
│   ├── manifest_schema.py       # Pydantic schema for manifest validation
│   └── manifest_store.py        # Read/write manifests to DB
│
├── slots/                       # Slot schema and platform config
│   ├── slot_schema.yaml         # Defines all slot types and rules
│   ├── archetypes/              # One YAML per layout archetype
│   │   ├── A_strip.yaml
│   │   ├── B_leaderboard.yaml
│   │   ├── C_square.yaml
│   │   ├── D_portrait.yaml
│   │   ├── E_thumbnail.yaml
│   │   ├── F_plain_image.yaml
│   │   ├── G_skyscraper.yaml
│   │   └── H_near_square.yaml
│   └── platform_variants.yaml   # Normalised form of the client CSV
│
├── composer/                    # Layout resolution logic
│   ├── composer.py              # Core layout composer
│   ├── text_fitter.py           # Text fitting cascade
│   ├── image_cropper.py         # Smart crop for hero images
│   └── slot_resolver.py         # Maps manifest components to archetype slots
│
├── renderer/                    # HTML/CSS generation and browser rendering
│   ├── renderer.py              # Orchestrates rendering per variant
│   ├── template_builder.py      # Builds HTML/CSS from composed layout
│   ├── templates/               # Jinja2 HTML templates per archetype
│   │   ├── base.html.j2
│   │   ├── leaderboard.html.j2
│   │   ├── portrait.html.j2
│   │   └── ...
│   └── playwright_capture.py    # Headless browser screenshot
│
├── optimiser/                   # File size and format optimisation
│   ├── optimiser.py             # Main optimiser
│   └── size_targets.yaml        # Per-platform file size constraints
│
├── qa/                          # QA checks and flagging
│   ├── qa_runner.py             # Automated checks post-render
│   └── qa_rules.yaml            # Rules for what constitutes a QA fail
│
├── dashboard/                   # Web UI for confirmation and QA review
│   ├── app.py                   # FastAPI backend
│   ├── frontend/                # Next.js frontend
│   └── api/
│       ├── manifest_api.py
│       ├── render_api.py
│       └── export_api.py
│
├── orchestrator/                # Pipeline orchestration
│   └── pipeline.py              # Prefect or Celery task graph
│
├── db/                          # Database models and migrations
│   ├── models.py
│   └── migrations/
│
├── exports/                     # Final output directory
│   └── {project_id}/
│       └── {creative_id}/
│           └── {platform}/
│               └── {dimension}.jpg
│
├── config.yaml                  # Global system config
└── requirements.txt
```

---

## 3. Component 1 — AI File Ingestion

### Purpose

Take the raw `.ai` file from the client, validate it, and hand it off to the extraction pipeline. This is the entry point of the entire system.

### How It Works

The `.ai` file format is based on PDF internally. Adobe Illustrator files can be parsed in two ways depending on what we need:

**Path A — Illustrator ExtendScript (preferred for accuracy)**

If Illustrator is available on the server (a licensed install), we run an ExtendScript `.jsx` script via command line that opens the file inside Illustrator, iterates all layers and sublayers, and exports each as SVG or PNG with metadata. This gives the highest fidelity — live text, exact vector shapes, embedded fonts.

```
Command:
/Applications/Adobe\ Illustrator\ 2024/Adobe\ Illustrator.app/Contents/MacOS/Adobe\ Illustrator \
  --headless \
  extendscript/export_layers.jsx \
  --input /uploads/creative-A.ai \
  --output /workspace/creative-A/layers/
```

**Path B — Inkscape CLI (open source fallback)**

If Illustrator is not available, Inkscape can open `.ai` files and export layers as SVG. It handles most modern AI files but may lose some Illustrator-specific effects.

```bash
inkscape creative-A.ai \
  --export-type=svg \
  --export-filename=creative-A-flat.svg
```

For layer-by-layer extraction in Inkscape, we use its Python extension API.

**Path C — pdf2svg + pdfminer (lowest fidelity fallback)**

Since `.ai` files embed PDF data, `pdf2svg` can extract vector content and `pdfminer` can extract text. This loses layer grouping but preserves text content and rough positioning. Used only when Paths A and B fail.

### The ExtendScript Layer Export Script

```javascript
// extendscript/export_layers.jsx
// Run inside Illustrator headless to export all layers

var doc = app.open(new File(arguments[0]));
var outputDir = new Folder(arguments[1]);

if (!outputDir.exists) outputDir.create();

var metadata = [];

for (var i = 0; i < doc.layers.length; i++) {
    var layer = doc.layers[i];
    var layerInfo = {
        id: "layer_" + String(i).padStart(3, "0"),
        name: layer.name,
        visible: layer.visible,
        locked: layer.locked,
        bounds: {
            x: layer.bounds[0],
            y: layer.bounds[1],
            width: layer.bounds[2] - layer.bounds[0],
            height: layer.bounds[3] - layer.bounds[1]
        },
        children: []
    };

    // Iterate sublayers and items within each layer
    for (var j = 0; j < layer.pageItems.length; j++) {
        var item = layer.pageItems[j];
        var child = {
            id: "layer_" + i + "_item_" + j,
            type: item.typename,  // TextFrame, PathItem, PlacedItem, GroupItem etc.
            bounds: {
                x: item.geometricBounds[0],
                y: item.geometricBounds[1],
                width: item.geometricBounds[2] - item.geometricBounds[0],
                height: item.geometricBounds[3] - item.geometricBounds[1]
            }
        };

        // Capture text content and font info if it's a text frame
        if (item.typename === "TextFrame") {
            child.text_content = item.contents;
            child.font_name = item.textRange.characterAttributes.textFont.name;
            child.font_size = item.textRange.characterAttributes.size;
            child.font_color = item.textRange.characterAttributes.fillColor;
        }

        // Export each item individually as SVG
        doc.selection = [item];
        var exportFile = new File(outputDir.fsName + "/" + child.id + ".svg");
        var svgOptions = new ExportOptionsSVG();
        svgOptions.saveMultipleArtboards = false;
        doc.exportFile(exportFile, ExportType.SVG, svgOptions);
        child.export_path = exportFile.fsName;

        layerInfo.children.push(child);
    }

    metadata.push(layerInfo);
}

// Write metadata JSON alongside exports
var metaFile = new File(outputDir.fsName + "/layer_metadata.json");
metaFile.open("w");
metaFile.write(JSON.stringify(metadata, null, 2));
metaFile.close();

doc.close(SaveOptions.DONOTSAVECHANGES);
```

### What the Ingestion Layer Produces

After this step, for each `.ai` file we have:

```
/workspace/creative-A/layers/
    layer_metadata.json       ← positions, types, text content, font info
    layer_000_item_0.svg      ← vector export of each item
    layer_000_item_1.svg
    layer_001_item_0.svg
    ...
    layer_001_item_0_raster.png  ← raster export for image-type items
```

### Implementation — `ai_parser.py`

```python
# ingestion/ai_parser.py

import subprocess
import json
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class RawLayer:
    id: str
    name: str
    layer_type: str          # TextFrame, PathItem, PlacedItem, GroupItem
    bounds: dict             # x, y, width, height
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]
    export_path: str         # Path to the exported SVG/PNG

class AIParser:
    def __init__(self, illustrator_path: str, workspace: Path):
        self.illustrator_path = illustrator_path
        self.workspace = workspace

    def parse(self, ai_file: Path) -> List[RawLayer]:
        output_dir = self.workspace / ai_file.stem / "layers"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Run ExtendScript
        result = subprocess.run([
            self.illustrator_path, "--headless",
            "extendscript/export_layers.jsx",
            str(ai_file), str(output_dir)
        ], capture_output=True, timeout=120)

        if result.returncode != 0:
            raise RuntimeError(f"Illustrator export failed: {result.stderr}")

        # Read the metadata JSON produced by the script
        meta_path = output_dir / "layer_metadata.json"
        with open(meta_path) as f:
            raw = json.load(f)

        layers = []
        for layer in raw:
            for child in layer.get("children", []):
                layers.append(RawLayer(
                    id=child["id"],
                    name=layer["name"],
                    layer_type=child["type"],
                    bounds=child["bounds"],
                    text_content=child.get("text_content"),
                    font_name=child.get("font_name"),
                    font_size=child.get("font_size"),
                    export_path=child.get("export_path")
                ))

        return layers
```

---

## 4. Component 2 — Layer Extraction Pipeline

### Purpose

Transform the raw layer list from the parser into enriched layer records with additional computed properties that the classifier will use. The parser pulls what Illustrator gives us. The extractor adds what we need to know.

### What Gets Added

- **Normalised bounding box** — as percentage of artboard, not absolute pixels. This makes comparisons scale-independent across different source artboard sizes.
- **Visual role hints** — is this item in the top-right corner? Bottom strip? Left half? These positional hints aid classification.
- **Text analysis** — character count, line count, presence of currency symbols, regulatory keywords (MahaRERA, RERA, Disclaimer), URLs.
- **Image fingerprint** — for raster/placed items, a perceptual hash to detect if the same image appears across multiple creatives (enables smart crop reuse).

### Implementation — `layer_extractor.py`

```python
# ingestion/layer_extractor.py

import re
from dataclasses import dataclass, field
from typing import List, Optional
from ingestion.ai_parser import RawLayer

@dataclass
class EnrichedLayer:
    id: str
    name: str
    layer_type: str
    bounds: dict
    normalised_bounds: dict           # x, y, w, h as 0.0-1.0 of artboard
    position_zone: str                # top-left, top-right, center, bottom-strip, etc.
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]
    text_char_count: Optional[int]
    text_line_count: Optional[int]
    contains_currency: bool = False
    contains_regulatory: bool = False
    contains_url: bool = False
    is_large_text: bool = False       # font_size > 30
    is_small_text: bool = False       # font_size < 14
    export_path: str = ""
    hints: List[str] = field(default_factory=list)

REGULATORY_PATTERNS = [
    r'maharera', r'rera', r'disclaimer', r'pr\d{10,}',
    r'registration', r'approved by'
]

CURRENCY_PATTERNS = [r'₹', r'cr\.', r'lakh', r'crore']

class LayerExtractor:
    def __init__(self, artboard_width: float, artboard_height: float):
        self.aw = artboard_width
        self.ah = artboard_height

    def enrich(self, raw_layers: List[RawLayer]) -> List[EnrichedLayer]:
        return [self._enrich_layer(l) for l in raw_layers]

    def _enrich_layer(self, layer: RawLayer) -> EnrichedLayer:
        nb = self._normalise_bounds(layer.bounds)
        zone = self._compute_zone(nb)

        text = layer.text_content or ""
        text_lower = text.lower()

        hints = []
        if zone in ["top-right", "top-left"]:
            hints.append("header_region")
        if zone in ["bottom-strip", "bottom-left", "bottom-right"]:
            hints.append("footer_region")
        if nb["w"] > 0.4 and nb["h"] > 0.4:
            hints.append("dominant_element")

        return EnrichedLayer(
            id=layer.id,
            name=layer.name,
            layer_type=layer.layer_type,
            bounds=layer.bounds,
            normalised_bounds=nb,
            position_zone=zone,
            text_content=text or None,
            font_name=layer.font_name,
            font_size=layer.font_size,
            text_char_count=len(text) if text else None,
            text_line_count=text.count("\n") + 1 if text else None,
            contains_currency=bool(re.search("|".join(CURRENCY_PATTERNS), text_lower)),
            contains_regulatory=bool(re.search("|".join(REGULATORY_PATTERNS), text_lower)),
            contains_url=bool(re.search(r'https?://|www\.', text_lower)),
            is_large_text=(layer.font_size or 0) > 30,
            is_small_text=0 < (layer.font_size or 0) < 14,
            export_path=layer.export_path,
            hints=hints
        )

    def _normalise_bounds(self, bounds: dict) -> dict:
        return {
            "x": bounds["x"] / self.aw,
            "y": bounds["y"] / self.ah,
            "w": bounds["width"] / self.aw,
            "h": bounds["height"] / self.ah,
        }

    def _compute_zone(self, nb: dict) -> str:
        cx = nb["x"] + nb["w"] / 2
        cy = nb["y"] + nb["h"] / 2

        if cy < 0.25:
            v = "top"
        elif cy > 0.75:
            v = "bottom"
        else:
            v = "mid"

        if cx < 0.33:
            h = "left"
        elif cx > 0.66:
            h = "right"
        else:
            h = "center"

        if nb["h"] < 0.1:
            return "strip"
        if v == "top" and h == "right":
            return "top-right"
        if v == "top" and h == "left":
            return "top-left"
        if v == "bottom":
            return "bottom-strip"

        return f"{v}-{h}"
```

---

## 5. Component 3 — Draft Manifest Generator

### Purpose

Take the enriched layers and automatically classify each one into a semantic role. Produce a draft manifest with confidence scores. High-confidence items are auto-assigned. Low-confidence items are flagged for human confirmation.

### Classification Rules

Rules are defined in `classifier/rules.yaml` and evaluated in priority order. The first rule that matches wins.

```yaml
# classifier/rules.yaml

rules:
  - id: rule_logo
    slot: logo
    conditions:
      - layer_type: [PathItem, GroupItem, PlacedItem]
      - name_contains: [logo, brand, sunteck]
      - OR:
          normalised_w_max: 0.25      # Logos are never full-width
          position_zone: [top-right, top-left]
    confidence: 0.95

  - id: rule_hero_image
    slot: hero_image
    conditions:
      - layer_type: [PlacedItem, RasterItem]
      - normalised_w_min: 0.35        # Dominant horizontal presence
      - normalised_h_min: 0.35        # Dominant vertical presence
    confidence: 0.90

  - id: rule_headline
    slot: headline
    conditions:
      - layer_type: TextFrame
      - is_large_text: true           # font_size > 30
      - text_char_count_max: 60
    confidence: 0.88

  - id: rule_price_block
    slot: price_block
    conditions:
      - layer_type: TextFrame
      - contains_currency: true
    confidence: 0.95

  - id: rule_legal
    slot: legal
    conditions:
      - OR:
          contains_regulatory: true
          contains_url: true
          is_small_text: true
      - position_zone: [top-right, top-left, bottom-strip]
    confidence: 0.85

  - id: rule_cta
    slot: cta
    conditions:
      - layer_type: [TextFrame, GroupItem]
      - name_contains: [cta, button, book, enquire, call]
      - OR:
          text_char_count_max: 30
          position_zone: [bottom-strip, mid-center]
    confidence: 0.82

  - id: rule_overlay_text
    slot: overlay_text
    conditions:
      - layer_type: TextFrame
      - position_zone: [bottom-left, bottom-strip]
      - hints_contains: footer_region
    confidence: 0.75

  - id: rule_sub_headline
    slot: sub_headline
    conditions:
      - layer_type: TextFrame
      - is_large_text: false
      - is_small_text: false
      - text_char_count_min: 20
      - text_char_count_max: 120
    confidence: 0.70

  - id: rule_body_copy
    slot: body_copy
    conditions:
      - layer_type: TextFrame
      - text_char_count_min: 60
      - text_line_count_min: 2
    confidence: 0.72

  - id: rule_divider
    slot: divider
    conditions:
      - layer_type: PathItem
      - normalised_h_max: 0.01        # Very thin horizontal element
      - normalised_w_min: 0.05
    confidence: 0.88

  - id: rule_bg_color
    slot: bg_color
    conditions:
      - layer_type: PathItem
      - normalised_w_min: 0.30
      - normalised_h_min: 0.30
      - hints_contains: dominant_element
    confidence: 0.80
```

### Implementation — `classifier.py`

```python
# classifier/classifier.py

import yaml
from typing import List, Tuple
from ingestion.layer_extractor import EnrichedLayer

CONFIDENCE_THRESHOLD_AUTO = 0.85   # Auto-assign above this
CONFIDENCE_THRESHOLD_FLAG = 0.50   # Flag for review below this
                                   # Between 0.50-0.85 = soft-assign, shown to designer

@dataclass
class ClassifiedLayer:
    layer: EnrichedLayer
    assigned_slot: str
    confidence: float
    rule_matched: str
    status: str   # "auto" | "review" | "unclassified"

class Classifier:
    def __init__(self, rules_path: str):
        with open(rules_path) as f:
            self.rules = yaml.safe_load(f)["rules"]

    def classify(self, layers: List[EnrichedLayer]) -> List[ClassifiedLayer]:
        results = []
        for layer in layers:
            slot, confidence, rule_id = self._match_rules(layer)
            
            if confidence >= CONFIDENCE_THRESHOLD_AUTO:
                status = "auto"
            elif confidence >= CONFIDENCE_THRESHOLD_FLAG:
                status = "review"
            else:
                status = "unclassified"
            
            results.append(ClassifiedLayer(
                layer=layer,
                assigned_slot=slot,
                confidence=confidence,
                rule_matched=rule_id,
                status=status
            ))
        return results

    def _match_rules(self, layer: EnrichedLayer) -> Tuple[str, float, str]:
        best_slot = "unknown"
        best_confidence = 0.0
        best_rule = "none"

        for rule in self.rules:
            if self._evaluate_conditions(layer, rule["conditions"]):
                if rule["confidence"] > best_confidence:
                    best_confidence = rule["confidence"]
                    best_slot = rule["slot"]
                    best_rule = rule["id"]

        return best_slot, best_confidence, best_rule

    def _evaluate_conditions(self, layer: EnrichedLayer, conditions: list) -> bool:
        for condition in conditions:
            if not self._check_condition(layer, condition):
                return False
        return True

    def _check_condition(self, layer: EnrichedLayer, condition: dict) -> bool:
        # Evaluate each condition key against layer properties
        for key, value in condition.items():
            if key == "OR":
                if not any(self._check_condition(layer, c) for c in value):
                    return False
            elif key == "layer_type":
                if layer.layer_type not in (value if isinstance(value, list) else [value]):
                    return False
            elif key == "name_contains":
                if not any(v.lower() in layer.name.lower() for v in value):
                    return False
            elif key == "is_large_text" and condition[key] != layer.is_large_text:
                return False
            elif key == "contains_currency" and condition[key] != layer.contains_currency:
                return False
            elif key == "contains_regulatory" and condition[key] != layer.contains_regulatory:
                return False
            elif key == "position_zone":
                if layer.position_zone not in (value if isinstance(value, list) else [value]):
                    return False
            elif key == "normalised_w_min":
                if layer.normalised_bounds["w"] < value:
                    return False
            elif key == "normalised_w_max":
                if layer.normalised_bounds["w"] > value:
                    return False
            elif key == "normalised_h_min":
                if layer.normalised_bounds["h"] < value:
                    return False
            elif key == "text_char_count_max":
                if (layer.text_char_count or 999) > value:
                    return False
            elif key == "text_char_count_min":
                if (layer.text_char_count or 0) < value:
                    return False
            elif key == "hints_contains":
                if value not in layer.hints:
                    return False
        return True
```

### What the Draft Manifest Looks Like

```yaml
# Generated draft manifest — before designer confirmation

creative_id: sunteck-altavia-creative-A
source_file: Money-Control-1280x540.ai
artboard_width: 1280
artboard_height: 540
status: draft
generated_at: 2024-02-23T10:00:00Z

components:
  - layer_id: layer_001_item_0
    layer_name: BG_Pool_Image
    assigned_slot: hero_image
    confidence: 0.90
    status: auto                  # Above 0.85 — auto-assigned
    export_path: layers/layer_001_item_0.png
    intrinsic_width: 720
    intrinsic_height: 540

  - layer_id: layer_002_item_0
    layer_name: Sunteck_Logo
    assigned_slot: logo
    confidence: 0.95
    status: auto
    export_path: layers/layer_002_item_0.svg

  - layer_id: layer_003_item_0
    layer_name: Altavia_Heading
    assigned_slot: headline
    confidence: 0.88
    status: auto
    text_content: "Yours, ALTAVIA"
    font_name: Garamond-Italic
    font_size: 48
    export_path: layers/layer_003_item_0.svg

  - layer_id: layer_004_item_0
    layer_name: Price_and_Description
    assigned_slot: price_block
    confidence: 0.95
    status: auto
    text_content: "Exclusive 3 & 4 Bed Residences Starting at ₹3.75 Cr."
    font_name: Futura-Bold
    font_size: 22
    export_path: layers/layer_004_item_0.svg

  - layer_id: layer_005_item_0
    layer_name: CTA_Bookings
    assigned_slot: cta
    confidence: 0.82
    status: review                # Between 0.50-0.85 — show to designer
    text_content: "Bookings Now Open"
    font_name: Futura-Bold
    font_size: 18
    export_path: layers/layer_005_item_0.svg

  - layer_id: layer_006_item_0
    layer_name: QR_Group
    assigned_slot: legal
    confidence: 0.85
    status: auto
    export_path: layers/layer_006_item_0.png

  - layer_id: layer_007_item_0
    layer_name: Pool_Label
    assigned_slot: overlay_text
    confidence: 0.75
    status: review
    text_content: "Rooftop Infinity Pool"
    font_size: 16
    export_path: layers/layer_007_item_0.svg

  - layer_id: layer_008_item_0
    layer_name: Rectangle_BG
    assigned_slot: bg_color
    confidence: 0.80
    status: review
    export_path: layers/layer_008_item_0.svg

  - layer_id: layer_009_item_0
    layer_name: Unknown_Shape_01
    assigned_slot: unknown
    confidence: 0.20
    status: unclassified          # Below 0.50 — must be manually resolved
    export_path: layers/layer_009_item_0.svg
```

---

## 6. Component 4 — Designer Confirmation UI

### Purpose

Present the draft manifest to a designer in a clear, visual interface. They confirm auto-assigned items, correct review-flagged items, classify unknowns, and lock the manifest. This is the only human step in the pipeline.

### What the UI Shows

The interface has three sections:

**Section 1 — Auto-assigned (review & confirm)**
Lists all items with confidence >= 0.85. Shows a thumbnail of the extracted layer alongside the assigned slot name. Designer can override if wrong. Batch-confirm all with one click if they look right.

**Section 2 — Needs Review**
Items with confidence 0.50-0.85 are shown prominently. For each, the designer sees:
- The layer thumbnail
- The system's best guess (assigned slot + confidence %)
- A dropdown to change the slot assignment
- A toggle to mark as "decorative" (excluded from all layouts)

**Section 3 — Unclassified**
Items below 0.50 confidence. Designer must make an active choice — assign to a slot, or mark as decorative. Cannot lock the manifest while any items remain in this section.

**Fitting Rules Panel**
Once slots are confirmed, designer sets per-component fitting rules:
- Required or optional
- Min font size (for text components)
- Crop anchor point (for images)
- Hide-below-width threshold

### Designer Actions Available

```
For each component:
  - Confirm assigned slot
  - Change to different slot
  - Mark as decorative (never renders)
  - Mark as required (never hidden)
  - Set min font size
  - Set crop anchor (for images): center / top / bottom / face-detect

For the manifest overall:
  - Lock manifest (only available when zero unclassified items remain)
  - Add a note (project-level comment)
  - Request re-extraction (if source file was updated)
```

### API Endpoints Backing the UI

```python
# dashboard/api/manifest_api.py

from fastapi import FastAPI, HTTPException
from manifest.manifest_store import ManifestStore

app = FastAPI()
store = ManifestStore()

@app.get("/manifest/{creative_id}")
def get_manifest(creative_id: str):
    """Return draft or locked manifest for a creative"""
    manifest = store.get(creative_id)
    if not manifest:
        raise HTTPException(404, "Creative not found")
    return manifest

@app.patch("/manifest/{creative_id}/component/{layer_id}")
def update_component(creative_id: str, layer_id: str, update: dict):
    """Update slot assignment or fitting rules for one component"""
    store.update_component(creative_id, layer_id, update)
    return {"status": "updated"}

@app.post("/manifest/{creative_id}/lock")
def lock_manifest(creative_id: str, confirmed_by: str):
    """Lock manifest — triggers variant render queue"""
    manifest = store.get(creative_id)
    unclassified = [c for c in manifest["components"] if c["status"] == "unclassified"]
    if unclassified:
        raise HTTPException(400, f"{len(unclassified)} components still unclassified")
    store.lock(creative_id, confirmed_by)
    # Trigger pipeline
    pipeline.trigger_render(creative_id)
    return {"status": "locked", "render_triggered": True}
```

---

## 7. Component 5 — Slot Schema & Platform Config

### Purpose

Define the stable, shared rules that govern all layouts across all projects. The slot schema tells the system what kinds of components exist and how they behave. The platform config tells it what variants to produce.

### Slot Schema

```yaml
# slots/slot_schema.yaml

slots:
  logo:
    description: Brand logo mark
    required: true
    fitting_rules:
      min_width_px: 60
      never_hide: true
      scale_proportionally: true
    fallback: escalate            # If absent from manifest, flag the creative

  hero_image:
    description: Primary visual / photography
    required: true
    fitting_rules:
      crop_to_fill: true
      default_anchor: center
    fallback: bg_color            # If absent, fill panel with brand bg colour

  headline:
    description: Primary text headline
    required: true
    fitting_rules:
      scale_range: [0.6, 1.0]    # Can go down to 60% of original size
      reflow: true
      never_hide: true
    fallback: escalate

  sub_headline:
    description: Location or property name subtitle
    required: false
    fitting_rules:
      scale_range: [0.6, 1.0]
      reflow: true
      hide_below_panel_height_px: 120
    fallback: hide

  price_block:
    description: Pricing information
    required: false
    fitting_rules:
      scale_range: [0.65, 1.0]
      reflow: true
      hide_below_panel_height_px: 180
    fallback: hide

  amenity_icons:
    description: Row of amenity icon+label groups
    required: false
    fitting_rules:
      hide_below_panel_width_px: 200
      scale_icons: true
    fallback: hide

  cta:
    description: Call to action text or button
    required: true
    fitting_rules:
      scale_range: [0.7, 1.0]
      never_hide: true
    fallback: escalate

  legal:
    description: QR code, RERA number, regulatory text
    required: false
    fitting_rules:
      hide_below_panel_width_px: 200
      min_width_px: 80
    fallback: hide

  overlay_text:
    description: Label overlaid on the hero image
    required: false
    fitting_rules:
      tied_to: hero_image
      hide_below_panel_height_px: 150
    fallback: hide

  bg_color:
    description: Background fill shape
    required: false
    fitting_rules:
      stretch_to_fill: true
    fallback: use_brand_color

  divider:
    description: Decorative horizontal rule
    required: false
    fitting_rules:
      hide_below_panel_height_px: 200
    fallback: hide

  hero_secondary:
    description: Second hero image (floor plan, aerial etc.)
    required: false
    fitting_rules:
      crop_to_fill: true
      hide_below_panel_width_px: 300
    fallback: hide
```

### Archetype Template — Leaderboard Example

```yaml
# slots/archetypes/B_leaderboard.yaml

id: B_leaderboard
description: Wide horizontal format with image on left, info panel on right
min_width: 800
aspect_ratio_min: 1.8
aspect_ratio_max: 4.0

panels:
  - id: hero_panel
    x_pct: 0
    width_pct: 55
    height_pct: 100
    slots:
      - slot: hero_image
        fill: true
        z_index: 1
      - slot: overlay_text
        position: bottom-left
        padding: 12px
        z_index: 2

  - id: info_panel
    x_pct: 55
    width_pct: 45
    height_pct: 100
    background: bg_color
    slots:
      - slot: logo
        position: top-right
        padding_top: 16px
        padding_right: 16px
      - slot: legal
        position: below-logo
        padding_right: 16px
      - slot: headline
        position: flow
        padding: 24px 20px 0 20px
      - slot: sub_headline
        position: flow
        padding: 4px 20px 0 20px
      - slot: divider
        position: flow
        padding: 12px 20px
      - slot: price_block
        position: flow
        padding: 0 20px
      - slot: divider
        position: flow
        padding: 12px 20px
      - slot: cta
        position: flow
        padding: 0 20px 20px 20px

size_overrides:
  - max_height_px: 300
    hide_slots: [divider, sub_headline]
  - max_height_px: 200
    hide_slots: [divider, sub_headline, price_block]
```

### Platform Variant Config — Normalised from CSV

```yaml
# slots/platform_variants.yaml (excerpt)

variants:

  - id: google_display_300x250
    platform: Google Display
    type: non_native
    width: 300
    height: 250
    max_file_size_kb: 200
    archetype: H_near_square
    format: jpg

  - id: google_display_728x90
    platform: Google Display
    type: non_native
    width: 728
    height: 90
    max_file_size_kb: 100
    archetype: A_strip
    format: jpg

  - id: facebook_leads_1080x1920
    platform: Facebook Leads Ads
    type: non_native
    width: 1080
    height: 1920
    max_file_size_kb: 200
    archetype: D_portrait
    format: jpg

  - id: google_search_1200x628_plain
    platform: Google Search
    type: plain_image            # Special type — strip all text and logo
    width: 1200
    height: 628
    max_file_size_kb: 200
    archetype: B_leaderboard
    format: jpg
    strip_slots: [logo, headline, sub_headline, price_block, cta, legal, overlay_text]

  - id: truecaller_logo_100x100
    platform: Truecaller
    type: logo
    width: 100
    height: 100
    max_file_size_kb: 100
    archetype: E_thumbnail
    format: png
    only_slots: [logo]
```

---

## 8. Component 6 — Layout Composer

### Purpose

For each variant, resolve which components from the manifest go into which slots of the archetype, apply visibility rules, and produce a composed layout specification that the renderer will consume. This is pure logic — no rendering happens here.

### What the Composer Produces

A `ComposedLayout` object — a complete, fully-resolved description of every element that should appear in the final image, with its exact position, size, content, and styling. Nothing ambiguous is passed to the renderer.

### The Composition Process

```
Step 1 — Select archetype for this variant
  Read variant config → get archetype ID → load archetype YAML

Step 2 — Apply special variant type rules
  If type = plain_image → strip specified slots from available components
  If type = logo → only_slots filter applied

Step 3 — Map manifest components to archetype slots
  For each slot in the archetype:
    Look for a matching component in the manifest
    If found: assign it to the slot
    If not found: apply fallback rule from slot_schema.yaml

Step 4 — Apply size override rules
  Check archetype size_overrides for this specific dimension
  Hide any slots flagged for this size

Step 5 — Resolve info panel height
  Count how many visible slots are in the info panel
  Calculate required height
  If > available height: run text fitting cascade

Step 6 — Text fitting cascade (per text component)
  Try 1: Reflow at current font size — does it fit?
  Try 2: Scale font down to min_size — does it fit?
  Try 3: If optional, hide the component
  Try 4: If required, flag for escalation — do not render

Step 7 — Hero image crop resolution
  Determine display area for hero image in this variant
  Apply crop anchor from manifest (center / top / face)
  Compute crop rectangle from source image dimensions

Step 8 — Output ComposedLayout object
```

### Implementation — `composer.py`

```python
# composer/composer.py

import yaml
from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class RenderedSlot:
    slot_name: str
    component_id: str
    export_path: str
    display_x: float           # px from left of canvas
    display_y: float           # px from top of canvas
    display_w: float
    display_h: float
    text_content: Optional[str]
    font_name: Optional[str]
    font_size: Optional[float]  # resolved after fitting
    visible: bool
    is_image: bool
    crop_rect: Optional[dict]   # for image slots: {x, y, w, h} into source

@dataclass
class ComposedLayout:
    creative_id: str
    variant_id: str
    canvas_width: int
    canvas_height: int
    slots: List[RenderedSlot]
    escalations: List[str]      # Slot names that couldn't be fitted — need human review

class LayoutComposer:
    def __init__(self, slot_schema_path, archetypes_dir, variants_config_path):
        with open(slot_schema_path) as f:
            self.slot_schema = yaml.safe_load(f)["slots"]
        with open(variants_config_path) as f:
            self.variants = {v["id"]: v for v in yaml.safe_load(f)["variants"]}
        self.archetypes_dir = archetypes_dir

    def compose(self, manifest: dict, variant_id: str) -> ComposedLayout:
        variant = self.variants[variant_id]
        archetype = self._load_archetype(variant["archetype"])

        W = variant["width"]
        H = variant["height"]

        component_map = {c["assigned_slot"]: c for c in manifest["components"]}

        # Apply variant type filters
        if "only_slots" in variant:
            component_map = {k: v for k, v in component_map.items() if k in variant["only_slots"]}
        if "strip_slots" in variant:
            component_map = {k: v for k, v in component_map.items() if k not in variant["strip_slots"]}

        rendered_slots = []
        escalations = []

        for panel in archetype["panels"]:
            panel_x = panel["x_pct"] / 100 * W
            panel_w = panel["width_pct"] / 100 * W
            panel_h = panel["height_pct"] / 100 * H
            panel_y = 0

            # Determine which size overrides apply
            hidden_slots = self._get_hidden_slots(archetype, H)

            flow_y = panel_y  # Running Y position for flow-positioned slots

            for slot_def in panel.get("slots", []):
                slot_name = slot_def["slot"]

                if slot_name in hidden_slots:
                    continue

                component = component_map.get(slot_name)
                slot_rules = self.slot_schema.get(slot_name, {})

                if not component:
                    # Apply fallback
                    fallback = slot_rules.get("fallback", "hide")
                    if fallback == "escalate" and slot_rules.get("required", False):
                        escalations.append(slot_name)
                    continue  # Skip — no component, fallback handled

                # Compute display geometry
                padding = self._parse_padding(slot_def.get("padding", "0"))
                display_x = panel_x + padding["left"]
                display_w = panel_w - padding["left"] - padding["right"]

                is_image = component.get("export_path", "").endswith((".png", ".jpg"))

                if slot_def.get("fill"):
                    display_y = panel_y
                    display_h = panel_h
                elif slot_def.get("position") == "flow":
                    display_y = flow_y + padding["top"]
                    display_h = self._estimate_slot_height(component, display_w, slot_rules)
                    flow_y = display_y + display_h + padding["bottom"]
                else:
                    display_y = panel_y + padding["top"]
                    display_h = self._estimate_slot_height(component, display_w, slot_rules)

                # Text fitting
                final_font_size = None
                if component.get("font_size"):
                    final_font_size, fits = self._fit_text(
                        component, display_w, display_h, slot_rules
                    )
                    if not fits:
                        if slot_rules.get("required"):
                            escalations.append(slot_name)
                            continue
                        else:
                            continue  # Hide optional component that won't fit

                crop_rect = None
                if is_image:
                    crop_rect = self._resolve_crop(component, display_w, display_h)

                rendered_slots.append(RenderedSlot(
                    slot_name=slot_name,
                    component_id=component["layer_id"],
                    export_path=component["export_path"],
                    display_x=display_x,
                    display_y=display_y,
                    display_w=display_w,
                    display_h=display_h,
                    text_content=component.get("text_content"),
                    font_name=component.get("font_name"),
                    font_size=final_font_size,
                    visible=True,
                    is_image=is_image,
                    crop_rect=crop_rect
                ))

        return ComposedLayout(
            creative_id=manifest["creative_id"],
            variant_id=variant_id,
            canvas_width=W,
            canvas_height=H,
            slots=rendered_slots,
            escalations=escalations
        )

    def _load_archetype(self, archetype_id: str) -> dict:
        path = f"{self.archetypes_dir}/{archetype_id}.yaml"
        with open(path) as f:
            return yaml.safe_load(f)

    def _get_hidden_slots(self, archetype: dict, height: int) -> List[str]:
        hidden = []
        for override in archetype.get("size_overrides", []):
            if height <= override.get("max_height_px", 9999):
                hidden.extend(override.get("hide_slots", []))
        return hidden

    def _fit_text(self, component, display_w, display_h, slot_rules):
        original_size = component["font_size"]
        scale_range = slot_rules.get("fitting_rules", {}).get("scale_range", [0.6, 1.0])
        min_size = original_size * scale_range[0]
        
        # Simple heuristic: estimate characters per line, lines per box
        for scale in [1.0, 0.9, 0.8, 0.7, scale_range[0]]:
            current_size = original_size * scale
            chars_per_line = display_w / (current_size * 0.55)  # rough char width ratio
            text = component.get("text_content", "")
            estimated_lines = max(1, len(text) / chars_per_line)
            estimated_height = estimated_lines * current_size * 1.4  # 1.4 line height
            if estimated_height <= display_h:
                return current_size, True

        never_hide = slot_rules.get("fitting_rules", {}).get("never_hide", False)
        return min_size, not never_hide  # If never_hide, return False → escalate

    def _estimate_slot_height(self, component, display_w, slot_rules):
        if component.get("font_size"):
            font_size = component["font_size"]
            text = component.get("text_content", "")
            chars_per_line = display_w / (font_size * 0.55)
            lines = max(1, len(text) / chars_per_line)
            return lines * font_size * 1.4 + 16  # 16px breathing room
        return 40  # Default non-text slot height

    def _resolve_crop(self, component, display_w, display_h) -> dict:
        src_w = component.get("intrinsic_width", display_w)
        src_h = component.get("intrinsic_height", display_h)
        anchor = component.get("crop_anchor", "center")

        scale = max(display_w / src_w, display_h / src_h)
        crop_w = display_w / scale
        crop_h = display_h / scale

        if anchor == "center":
            crop_x = (src_w - crop_w) / 2
            crop_y = (src_h - crop_h) / 2
        elif anchor == "top":
            crop_x = (src_w - crop_w) / 2
            crop_y = 0
        elif anchor == "bottom":
            crop_x = (src_w - crop_w) / 2
            crop_y = src_h - crop_h
        else:
            crop_x = (src_w - crop_w) / 2
            crop_y = (src_h - crop_h) / 2

        return {"x": crop_x, "y": crop_y, "w": crop_w, "h": crop_h}

    def _parse_padding(self, padding_str) -> dict:
        parts = str(padding_str).replace("px", "").split()
        parts = [float(p) for p in parts]
        if len(parts) == 1:
            return {"top": parts[0], "right": parts[0], "bottom": parts[0], "left": parts[0]}
        if len(parts) == 2:
            return {"top": parts[0], "right": parts[1], "bottom": parts[0], "left": parts[1]}
        if len(parts) == 4:
            return {"top": parts[0], "right": parts[1], "bottom": parts[2], "left": parts[3]}
        return {"top": 0, "right": 0, "bottom": 0, "left": 0}
```

---

## 9. Component 7 — HTML/CSS Rendering Engine

### Purpose

Take the `ComposedLayout` object from the composer and produce the final pixel-perfect image. The rendering approach uses HTML/CSS as an intermediate representation, rendered by a headless Playwright browser. This is the recommended approach because CSS handles font rendering, text reflow, image cropping (`object-fit`), and layering natively and correctly.

### Why HTML/CSS over Pillow/Cairo Direct

| Concern | Pillow/Cairo | HTML/CSS + Playwright |
|---|---|---|
| Text reflow | Manual calculation | Native CSS |
| Font rendering | Limited, cross-platform inconsistent | Browser-quality |
| object-fit / crop | Manual pixel math | `object-fit: cover` |
| SVG elements | Requires extra library | Native browser support |
| Debugging | Black box — inspect output only | Open the HTML in a browser |
| z-index and layering | Manual draw order | CSS z-index |
| Transparency / alpha | Supported | Supported |

### Jinja2 Template — Leaderboard Archetype

```html
{# renderer/templates/leaderboard.html.j2 #}
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    width: {{ layout.canvas_width }}px;
    height: {{ layout.canvas_height }}px;
    overflow: hidden;
    font-family: sans-serif;
    display: flex;
  }
  .hero-panel {
    position: relative;
    width: {{ hero_panel_width_pct }}%;
    height: 100%;
    overflow: hidden;
  }
  .hero-panel img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: {{ hero_anchor }};  {# e.g. "center center" #}
  }
  .overlay-text {
    position: absolute;
    bottom: 12px;
    left: 12px;
    color: white;
    font-size: {{ overlay_font_size }}px;
    font-family: '{{ overlay_font }}';
    text-shadow: 0 1px 4px rgba(0,0,0,0.6);
  }
  .info-panel {
    width: {{ info_panel_width_pct }}%;
    height: 100%;
    background-color: {{ bg_color }};
    display: flex;
    flex-direction: column;
    padding: 0;
    overflow: hidden;
  }
  .logo-row {
    display: flex;
    justify-content: flex-end;
    padding: 16px 16px 0 16px;
  }
  .logo-row img {
    max-width: {{ logo_max_width }}px;
    height: auto;
  }
  .legal-row {
    display: flex;
    justify-content: flex-end;
    padding: 4px 16px 0 16px;
  }
  .legal-row img {
    max-width: {{ legal_max_width }}px;
    height: auto;
  }
  .content-area {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 16px 20px;
    gap: 8px;
  }
  .headline {
    font-family: '{{ headline_font }}', Georgia, serif;
    font-size: {{ headline_font_size }}px;
    font-style: italic;
    color: #1a1a1a;
    line-height: 1.2;
  }
  .sub-headline {
    font-family: '{{ sub_headline_font }}', Arial, sans-serif;
    font-size: {{ sub_headline_font_size }}px;
    color: #444;
  }
  .divider {
    width: 40px;
    height: 1px;
    background: #888;
    margin: 4px 0;
  }
  .price-block {
    font-family: '{{ price_font }}', Arial, sans-serif;
    font-size: {{ price_font_size }}px;
    font-weight: bold;
    color: #1a1a1a;
    line-height: 1.4;
  }
  .cta {
    font-family: '{{ cta_font }}', Arial, sans-serif;
    font-size: {{ cta_font_size }}px;
    font-weight: bold;
    color: #1a1a1a;
    margin-top: 8px;
  }
</style>
</head>
<body>

<div class="hero-panel">
  <img src="{{ hero_image_path }}" />
  {% if overlay_text_visible %}
  <div class="overlay-text">{{ overlay_text }}</div>
  {% endif %}
</div>

<div class="info-panel">
  <div class="logo-row">
    <img src="{{ logo_path }}" />
  </div>
  {% if legal_visible %}
  <div class="legal-row">
    <img src="{{ legal_path }}" />
  </div>
  {% endif %}
  <div class="content-area">
    <div class="headline">{{ headline_text }}</div>
    {% if sub_headline_visible %}
    <div class="sub-headline">{{ sub_headline_text }}</div>
    {% endif %}
    {% if divider_visible %}
    <div class="divider"></div>
    {% endif %}
    {% if price_visible %}
    <div class="price-block">{{ price_text }}</div>
    {% endif %}
    {% if divider_visible %}
    <div class="divider"></div>
    {% endif %}
    <div class="cta">{{ cta_text }}</div>
  </div>
</div>

</body>
</html>
```

### Playwright Capture

```python
# renderer/playwright_capture.py

import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

async def capture(html_path: Path, output_path: Path, width: int, height: int):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(
            viewport={"width": width, "height": height}
        )
        await page.goto(f"file://{html_path.absolute()}")
        await page.wait_for_load_state("networkidle")

        await page.screenshot(
            path=str(output_path),
            clip={"x": 0, "y": 0, "width": width, "height": height},
            type="png",
            full_page=False
        )

        await browser.close()

def render_variant(html_path: Path, output_path: Path, width: int, height: int):
    asyncio.run(capture(html_path, output_path, width, height))
```

### Font Handling

Web fonts are a critical detail. The system:

1. Collects all font names from the manifest at ingestion time (`font_collector.py`)
2. Looks for matching `.ttf` or `.otf` files in the project's font folder (client provides these alongside the AI file)
3. Embeds them as `@font-face` declarations in the HTML template so Playwright renders them correctly
4. If a font is missing, falls back to the closest system font and flags a warning in the QA report

```css
/* Injected into each template by template_builder.py */
@font-face {
  font-family: 'Garamond-Italic';
  src: url('/fonts/Garamond-Italic.ttf') format('truetype');
}
@font-face {
  font-family: 'Futura-Bold';
  src: url('/fonts/Futura-Bold.ttf') format('truetype');
}
```

---

## 10. Component 8 — Image Optimiser & Exporter

### Purpose

The rendered PNG from Playwright is lossless and unoptimised. Most platform variants have strict file size limits (100KB, 200KB, 40KB). This component compresses and converts each render to meet the target spec.

### Optimisation Strategy

```
Input: unoptimised PNG
Target: per-variant file size constraint (from platform_variants.yaml)

Step 1: Convert to target format (JPG for most, PNG for logo/transparent variants)
Step 2: Apply quality sweep
  - Start at quality=90
  - Check file size
  - If over limit, reduce quality by 5 and retry
  - Floor at quality=60 — if still over, resize canvas by 90% and repeat
  - If still over at 60% quality + 90% dimensions, flag for manual review
Step 3: Strip metadata (EXIF, color profiles if not needed)
Step 4: Write to organised output path
```

### Implementation — `optimiser.py`

```python
# optimiser/optimiser.py

from PIL import Image
import io
from pathlib import Path

class Optimiser:
    def optimise(self, input_png: Path, output_path: Path,
                 target_format: str, max_size_kb: int,
                 width: int, height: int) -> dict:

        img = Image.open(input_png)

        if target_format == "jpg":
            img = img.convert("RGB")

        result = self._compress_to_target(img, target_format, max_size_kb)

        if result["success"]:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(result["data"])
            return {"status": "ok", "file_size_kb": result["size_kb"], "quality": result["quality"]}
        else:
            return {"status": "flag", "reason": "Could not meet file size target", "file_size_kb": result["size_kb"]}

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

        # Last resort — scale down 90%
        w, h = img.size
        img_small = img.resize((int(w * 0.9), int(h * 0.9)), Image.LANCZOS)
        buffer = io.BytesIO()
        img_small.save(buffer, format="JPEG", quality=65, optimize=True)
        size_kb = len(buffer.getvalue()) / 1024
        return {"success": size_kb <= max_kb, "data": buffer.getvalue(), "size_kb": size_kb, "quality": 65}
```

### Output File Organisation

```
exports/
  sunteck-altavia/
    creative-A/
      Google_Display/
        creative-A_300x250.jpg
        creative-A_728x90.jpg
        creative-A_970x250.jpg
      Facebook/
        creative-A_1080x1080.jpg
        creative-A_1080x1920.jpg
      Taboola/
        creative-A_1200x674.jpg
        ...
    creative-B/
      Google_Display/
        ...
```

---

## 11. Component 9 — QA & Review Dashboard

### Automated QA Checks

After rendering and optimisation, an automated QA pass runs before anything is surfaced to the human reviewer. It checks:

```yaml
# qa/qa_rules.yaml

checks:
  - id: dimensions_exact
    description: Output image dimensions match the spec exactly
    severity: error          # error = block, warning = flag

  - id: file_size_within_limit
    description: File size is at or below platform max
    severity: error

  - id: required_slots_present
    description: Logo, headline, and CTA are visually present
    method: region_check     # Checks pixel variance in expected regions
    severity: error

  - id: text_not_clipped
    description: No text element is cut off at canvas edge
    method: edge_pixel_scan  # Scans 5px from each edge for text-coloured pixels
    severity: warning

  - id: logo_minimum_size
    description: Logo region is at least 60px wide
    severity: warning

  - id: no_pure_white_output
    description: Output is not a blank white image (render failure indicator)
    severity: error

  - id: font_rendered_correctly
    description: Expected font family is present (not fallen back to system font)
    method: font_metadata_check
    severity: warning
```

### Review Dashboard — What Designers See

Each variant is shown in a grid view organised by platform. Each card shows:

- The rendered image at actual size (or scaled if very large)
- A green/yellow/red status badge from QA
- File size and dimensions
- Any QA warnings or errors listed beneath

**Batch approval workflow:**

```
All variants with green status → "Approve All Green" button
Variants with warnings → Individual approve / fix buttons
Variants with errors → Cannot be approved, must fix pipeline config or re-render
```

**Fix options available from the dashboard:**

```
Re-render with different crop anchor
Re-render with smaller font size (overrides manifest)
Re-render hiding an optional element
Flag for designer to manually produce this variant
```

---

## 12. Component 10 — Orchestration Layer

### Purpose

Coordinate the full pipeline from manifest lock through to export. Manage task queuing, retries, parallelism, and state tracking across potentially 80+ variants per creative.

### Task Graph

```
trigger_render(creative_id)
    │
    ├─→ load_manifest(creative_id)
    │
    ├─→ for each variant in platform_variants:
    │       │
    │       ├─→ compose_layout(manifest, variant_id)          [parallel]
    │       │       └─→ builds ComposedLayout object
    │       │
    │       ├─→ build_html_template(composed_layout)           [parallel]
    │       │       └─→ writes .html file to workspace
    │       │
    │       ├─→ playwright_render(html_path, variant)          [parallel, max 4 workers]
    │       │       └─→ writes .png to workspace
    │       │
    │       ├─→ optimise(png_path, variant)                    [parallel]
    │       │       └─→ writes final .jpg to exports/
    │       │
    │       └─→ qa_check(output_path, variant)                 [parallel]
    │               └─→ writes QA result to DB
    │
    └─→ notify_dashboard(creative_id)
            └─→ signals UI that all variants are ready for review
```

### Implementation using Prefect

```python
# orchestrator/pipeline.py

from prefect import flow, task
from prefect.task_runners import ConcurrentTaskRunner

@task
def compose_layout_task(manifest, variant_id):
    from composer.composer import LayoutComposer
    composer = LayoutComposer(...)
    return composer.compose(manifest, variant_id)

@task
def render_task(composed_layout):
    from renderer.renderer import Renderer
    renderer = Renderer(...)
    return renderer.render(composed_layout)

@task
def optimise_task(render_output, variant):
    from optimiser.optimiser import Optimiser
    opt = Optimiser()
    return opt.optimise(render_output.png_path, ...)

@task
def qa_task(optimised_output, variant):
    from qa.qa_runner import QARunner
    runner = QARunner()
    return runner.run(optimised_output, variant)

@flow(task_runner=ConcurrentTaskRunner())
def render_all_variants(creative_id: str):
    from manifest.manifest_store import ManifestStore
    from slots.platform_variants import load_variants

    manifest = ManifestStore().get(creative_id)
    variants = load_variants()

    results = []
    for variant in variants:
        layout = compose_layout_task.submit(manifest, variant["id"])
        render = render_task.submit(layout)
        optimised = optimise_task.submit(render, variant)
        qa = qa_task.submit(optimised, variant)
        results.append(qa)

    return [r.result() for r in results]
```

---

## 13. Database Schema

```sql
-- Projects: one per client campaign
CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    client_name TEXT,
    campaign_name TEXT,
    created_at TIMESTAMP
);

-- Creatives: one per .ai file received
CREATE TABLE creatives (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES projects(id),
    source_filename TEXT,
    artboard_width INTEGER,
    artboard_height INTEGER,
    status TEXT,         -- 'ingested' | 'draft' | 'confirmed' | 'rendered'
    confirmed_by TEXT,
    confirmed_at TIMESTAMP,
    created_at TIMESTAMP
);

-- Components: one row per classified layer, per creative
CREATE TABLE components (
    id TEXT PRIMARY KEY,
    creative_id TEXT REFERENCES creatives(id),
    layer_id TEXT,
    layer_name TEXT,
    assigned_slot TEXT,
    confidence REAL,
    status TEXT,         -- 'auto' | 'review' | 'unclassified' | 'decorative'
    text_content TEXT,
    font_name TEXT,
    font_size REAL,
    crop_anchor TEXT,
    fitting_rules JSONB,
    export_path TEXT,
    intrinsic_width INTEGER,
    intrinsic_height INTEGER,
    updated_at TIMESTAMP
);

-- Variants: one row per platform/dimension
CREATE TABLE variants (
    id TEXT PRIMARY KEY,
    platform TEXT,
    type TEXT,
    width INTEGER,
    height INTEGER,
    max_file_size_kb INTEGER,
    archetype TEXT,
    format TEXT
);

-- Render outputs: one row per creative × variant
CREATE TABLE render_outputs (
    id TEXT PRIMARY KEY,
    creative_id TEXT REFERENCES creatives(id),
    variant_id TEXT REFERENCES variants(id),
    output_path TEXT,
    file_size_kb REAL,
    render_status TEXT,   -- 'pending' | 'rendered' | 'optimised' | 'qa_pass' | 'qa_fail' | 'escalated'
    qa_results JSONB,
    escalation_reason TEXT,
    approved_by TEXT,
    approved_at TIMESTAMP,
    rendered_at TIMESTAMP
);
```

---

## 14. End-to-End Data Flow

```
1.  CLIENT uploads .ai file via dashboard
2.  SYSTEM saves file, creates creatives record (status: ingested)
3.  INGESTION runs ExtendScript → layer_metadata.json + SVG exports
4.  EXTRACTOR enriches layers with normalised bounds, position zones, text analysis
5.  CLASSIFIER runs rule matching → assigns slots + confidence scores
6.  MANIFEST GENERATOR builds draft YAML → stored in DB (status: draft)
7.  DESIGNER logs into dashboard, sees draft manifest
8.  DESIGNER confirms / corrects all components → locks manifest (status: confirmed)
9.  PIPELINE TRIGGER fires → queues all variants for this creative
10. COMPOSER resolves each variant → produces ComposedLayout objects
11. TEMPLATE BUILDER writes HTML/CSS file per variant
12. PLAYWRIGHT renders HTML → PNG per variant
13. OPTIMISER compresses PNG → target format + file size per variant
14. QA RUNNER checks each output → writes pass/fail + warnings to DB
15. DASHBOARD notifies designer: "80 variants ready for review"
16. DESIGNER spot-checks, batch approves green variants, reviews flagged ones
17. EXPORTER packages approved variants → organised folder by platform
18. CLIENT downloads export package
```

---

## 15. Error Handling Strategy

### Escalation Levels

```
LEVEL 1 — Auto-fixed
  System resolves without human input
  Examples: font scales down, optional element hidden, image crops to fit
  Logged but not surfaced unless QA warnings enabled

LEVEL 2 — QA Warning
  Variant renders but something may be suboptimal
  Surfaced in QA dashboard with yellow badge
  Designer can approve or trigger re-render
  Examples: font below min-size threshold, logo smaller than ideal

LEVEL 3 — QA Error / Render Blocked
  Variant cannot be approved in current state
  Red badge in dashboard, cannot bulk-approve
  Examples: required slot missing, file size cannot meet target, text clipping detected
  Designer must change config or manually produce

LEVEL 4 — Pipeline Failure
  System error — exception logged, variant marked failed
  Dashboard shows error details
  Examples: Illustrator export failed, Playwright crash, corrupt source asset
  Requires developer investigation
```

### Retry Logic

Each pipeline task has automatic retry with exponential backoff for transient failures (Playwright timeout, file write contention). After 3 retries, the task is escalated to Level 4.

---

## 16. Tech Stack Summary

| Layer | Technology | Why |
|---|---|---|
| AI File Export | Adobe Illustrator ExtendScript / Inkscape CLI | Highest fidelity layer extraction |
| Backend API | FastAPI (Python) | Fast, async, excellent type validation |
| Orchestration | Prefect | Parallel task graphs, retry logic, monitoring |
| Classification | Python + YAML rules | Transparent, editable without redeployment |
| Template Engine | Jinja2 | Clean HTML generation, easy to debug |
| Rendering | Playwright (headless Chromium) | Browser-quality text and SVG rendering |
| Image Optimisation | Pillow + sharp (Node) | Pillow for transform, sharp for compression |
| Database | PostgreSQL | JSONB support for flexible QA results and fitting rules |
| Frontend Dashboard | Next.js + Tailwind | Fast to build, good image rendering in browser |
| File Storage | Local filesystem or S3 | S3 for production multi-user deployment |
| Font Management | @font-face injection in HTML templates | Ensures correct fonts in Playwright renders |
| Smart Crop (optional) | smartcrop.py or Google Vision API | Subject-aware image cropping |

---

## 17. Phased Build Plan

### Phase 1 — Foundation (Weeks 1–3)
- Set up repository structure and database schema
- Build AI ingestion using Inkscape CLI (defer Illustrator license if needed)
- Build layer extractor with enrichment
- Build classifier with initial rule set
- Build manifest generator and database storage
- Outcome: Given an AI file, system produces a draft manifest JSON

### Phase 2 — Confirmation UI (Weeks 4–5)
- Build FastAPI backend with manifest endpoints
- Build minimal Next.js UI for manifest confirmation
- Implement manifest locking
- Outcome: Designer can confirm manifest via browser

### Phase 3 — Rendering Pipeline (Weeks 6–8)
- Build slot schema and 3–4 priority archetypes (leaderboard, strip, portrait, square)
- Build layout composer for those archetypes
- Build Jinja2 HTML templates for each
- Build Playwright capture
- Outcome: Can render 20+ variants for confirmed creatives

### Phase 4 — Optimisation & QA (Week 9)
- Build Pillow optimiser with quality sweep
- Build QA runner with core checks
- Build QA dashboard view
- Outcome: Full pipeline from AI file to approved, optimised exports

### Phase 5 — Scale & Polish (Weeks 10–12)
- Add remaining archetypes for all 80+ variants
- Add Prefect orchestration for parallelism
- Add font management pipeline
- Add smart crop
- Export package organiser
- Outcome: Production-ready system handling full client CSV

---

*Document version 1.0 | System design for Creative Variant Automation*