# Creative Variant Automation System — Refined Architecture

---

## Table of Contents

1. [System Overview & Philosophy](#1-system-overview--philosophy)
2. [Handling .ai Files Without Illustrator](#2-handling-ai-files-without-illustrator)
3. [Modular Microservice Architecture](#3-modular-microservice-architecture)
4. [Component 1 — Ingestion & Extraction Service (The "Slicer")](#4-component-1--ingestion--extraction-service-the-slicer)
5. [Component 2 — Classification & Manifest API (The "Brain")](#5-component-2--classification--manifest-api-the-brain)
6. [Component 3 — Designer UI (The "Control Room")](#6-component-3--designer-ui-the-control-room)
7. [Component 4 — The Rendering Engine (The "Factory")](#7-component-4--the-rendering-engine-the-factory)
8. [Component 5 — QA & Output Delivery (The "Inspector")](#8-component-5--qa--output-delivery-the-inspector)
9. [Database & Shared State](#9-database--shared-state)
10. [Phased "Piece-by-Piece" Build Plan](#10-phased-piece-by-piece-build-plan)

---

## 1. System Overview & Philosophy

**The Goal:** Automatically produce 80+ platform variants from a single Adobe Illustrator `.ai` file, without human resizing, and without a licensed Adobe Illustrator instance running on the server.

**The Principles:**
- **Decoupled & Modular**: The system is fully event-driven (using queues like Redis/Celery or RabbitMQ). If the rendering engine crashes, the extraction pipeline is unaffected. You can build and test Component 1 completely independently of Component 2.
- **Manifest-Driven Determinism**: Instead of AI making design decisions on the fly, we extract layers, classify them, construct a JSON/YAML "Manifest", have a human lock it once, and then generate all variants deterministically.
- **HTML/CSS as the Rendering Medium**: Instead of manipulating canvas grids directly, we translate the manifest into DOM elements and use Headless CSS/Playwright to compose and screenshot the variants. Web browsers are the ultimate battle-tested layout engines.

---

## 2. Handling .ai Files Without Illustrator

The biggest hurdle for programmatic creative automation is the proprietary Adobe `.ai` format. Since we cannot run Illustrator on the server, we rely on the fact that almost all `.ai` files are saved with **"Create PDF Compatible File"** enabled by default. 

Embedded within the `.ai` wrapper is a fully valid, rich PDF.

### The Pipeline Alternative:
1. **Ghostscript / Inkscape CLI**: We use Inkscape (headless) to parse the vector objects out of the `.ai` file and convert them into isolated standard SVGs.
2. **PyMuPDF (`fitz`) / pdfminer.six**: We parse the PDF data stream to accurately extract live text layers, bounding boxes, font names, font sizes, and character content.
3. **ImageMagick**: To rasterize embedded bitmap objects.

**If all open-source local fallbacks fail for extremely complex files:** 
We can implement a fast abstraction layer that sends the file to the **Adobe Creative Cloud Extract API** (Cloud API) to fetch layer renditions in a headless manner without managing a local Illustrator server. But the open-source pipeline is the default first step.

---

## 3. Modular Microservice Architecture

Instead of a monolithic script, the system utilizes a **hub-and-spoke message queue model**.

```mermaid
graph TD;
    Client[/Client Uploads .ai/] --> API[API Gateway / Dashboard]
    API -.->|Event: file_uploaded| Queues[(Message Queue - Redis)]
    
    Queues -.->|Task: extract_layers| Ingestion[1. Ingestion Worker]
    Ingestion --> DB[(PostgreSQL)]
    
    Ingestion -.->|Task: classify| Classifier[2. Classification Worker]
    Classifier --> DB
    
    API <-->|Review & Confirm| Designer[3. Designer UI]
    Designer -.->|File Locked, Task: render| Queues
    
    Queues -.->|Task: render_variant| Renderer[4. Render Workers]
    Renderer --> Storage[S3 / Local Exports]
    Renderer -.->|Task: qa_check| QA[5. QA Worker]
    
    QA --> DB
```

You can build these 5 components entirely piece by piece.

---

## 4. Component 1 — Ingestion & Extraction Service (The "Slicer")

**Responsibility:** Take a raw `.ai` file, break it down, and export each component (text, vector logomark, background image) into standard web-safe formats alongside rigorous metadata.

**Implementation Details:**
- **Worker Environment:** A Python worker running `Inkscape CLI`, `ImageMagick`, and `PyMuPDF`.
- **Flow:**
  1. Rename `.ai` to `.pdf`.
  2. Parse the PDF structure to identify layered objects and their normalized bounds (`x, y, w, h` as percentages of the total artboard).
  3. Extract text content exactly, including font family names and sizes.
  4. Export each vector/image group as a standalone `.png` and `.svg`.
- **Output:** A directory of assets and a `layer_metadata.json` containing the raw anatomical breakdown of the ad.

---

## 5. Component 2 — Classification & Manifest API (The "Brain")

**Responsibility:** Analyze the extracted layers and guess what they are (Logo, Hero Image, Disclaimer, CTA) to build the Draft Manifest.

**Implementation Details:**
- **Technology:** Pure Python, `Pydantic` heavily used for schema validation.
- **Rules Engine:** Simple YAML-driven heuristic rules (`Normalised area > 40% & format = Image -> Hero Image`; `Contains '₹' or 'crore' -> Price Block`).
- **Confidence Scoring:** Assign a confidence score (0.0 to 1.0) to every decision. 
  - `> 0.85` = Auto-assign.
  - `< 0.85` = Flag for human review.
- **Output:** A JSON Manifest describing the ad.

---

## 6. Component 3 — Designer UI (The "Control Room")

**Responsibility:** The single human touchpoint. A designer opens the Draft Manifest, fixes any misclassifications, sizes fonts, sets crop anchors, and clicks "Lock".

**Implementation Details:**
- **Backend:** FastAPI surfacing the PostgreSQL DB.
- **Frontend:** Next.js / React app.
- **Features:** 
  - See the draft slots visually mapped.
  - Override a component (e.g., "No, this text is the Sub-Headline, not the Main Headline").
  - Set image crop anchors ("Keep face centered").
  - Lock the manifest to trigger the Render Queue.

---

## 7. Component 4 — The Rendering Engine (The "Factory")

**Responsibility:** Given a Locked Manifest and a target platform config (e.g., Google Display 300x250), dynamically generate the variant. 

**Implementation Details:**
- **Technology:** Jinja2 (HTML Templating) + CSS + Playwright (Headless Chromium) + Pillow (Optimization).
- **The Composer:** Resolves which manifest elements go to which CSS classes based on predefined constraints (Archetypes) for that specific size.
- **Text Fitting:** CSS `container-queries` or JavaScript measuring logic inside Playwright ensures text isn't cut off. Reflows naturally.
- **Export:** Playwright snapshots the DOM to a lossless `.png`.
- **Optimization:** Pillow/ImageMagick squeezes the `.png` to `.jpg` until it falls under strict platform limits (e.g., `<200KB`).

---

## 8. Component 5 — QA & Output Delivery (The "Inspector")

**Responsibility:** Catch missing logos, empty squares, or files that are too large before the client sees them.

**Implementation Details:**
- Runs immediately after a variant is optimized.
- Checks:
  1. Does output dimensions perfectly match target dimensions?
  2. Is output file size `<= max_file_size_kb`?
  3. Is the image purely white/blank? (Render failure).
- If it passes, status updates to `GREEN` in the DB.
- Outputs are zipped and securely served via the Dashboard or sent via pre-signed S3 URLs.

---

## 9. Database & Shared State

To ensure modularity works, all state lives in standard robust relational tables.

```sql
-- Campaigns/Projects
projects (id, name, created_at)

-- Source files ingested
creatives (id, project_id, filename, width, height, status, confirmed_by)

-- The atomic bits of a creative
components (id, creative_id, layer_name, assigned_slot, confidence, slot_status, metadata_json_blob)

-- Pre-defined platforms and rules
platform_variants (id, platform_name, format_type, width, height, max_size_kb)

-- The actual finished products
render_outputs (id, creative_id, variant_id, s3_url, file_size_kb, status_enum, qa_results_json)
```

---

## 10. Phased "Piece-by-Piece" Build Plan

Because this architecture is fully decoupled via background queues and a shared database, we can build it iteratively.

### Phase 1: The Core Converter (Weeks 1-2)
**Goal:** Build Component 1 and the skeleton of Component 4 locally.
- Implement the Inkscape/PyMuPDF parser to successfully extract `.ai/pdf` to a folder of SVGs/PNGs + metadata JSON.
- Build a manual HTML template and Playwright script to prove we can stitch CSS + SVGs back into a high-quality JPG.
- *No UI, No Queues, just pure Python scripts.*

### Phase 2: The Classifier Brain (Week 3)
**Goal:** Build Component 2.
- Set up PostgreSQL schema.
- Write the `classifier.py` script. Feed it Phase 1's metadata JSON and watch it correctly label Logo, Hero, Text, CTA. 
- *Output:* Successfully generating clean Draft Manifest JSONs in the DB.

### Phase 3: The Human Interface (Weeks 4-5)
**Goal:** Build Component 3.
- Stand up the Next.js Frontend and FastAPI Backend.
- Display the Draft Manifests visually.
- Allow a designer to modify and "Lock" a manifest in the DB.

### Phase 4: Scalable Queue & Rendering Factory (Weeks 6-7)
**Goal:** Introduce RabbitMQ/Redis caching and build the distributed Component 4.
- Implement Celery/RQ workers.
- When "Lock" happens in Phase 3, trigger 80 parallel render jobs.
- Build the "Archetype" logic to map 1 manifest to 80 different HTML layout structures.

### Phase 5: QA, Export, and Polish (Weeks 8+)
**Goal:** Component 5 execution.
- Add the `optimiser.py` layer to compress images based on platform rules.
- Add automated QA sweeps.
- Build down-loadable zip bundling for the finalized campaigns.

---
*Prepared as a highly scalable, server-safe iteration of the original concept plan.*
