from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from classifier.manifest_store import ManifestStore
import os
from pathlib import Path

app = FastAPI(title="Creative Variant System API")

# Enable CORS for the Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize store pointing to our workspace
workspace_path = os.environ.get("WORKSPACE_PATH", "./workspace")
store = ManifestStore(workspace_path=workspace_path)

class ComponentUpdateRequest(BaseModel):
    assigned_slot: str
    status: str

class LockManifestRequest(BaseModel):
    confirmed_by: str

@app.get("/api/manifests/{creative_id}")
def get_manifest(creative_id: str):
    """Return draft or locked manifest for a creative"""
    manifest = store.get(creative_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Creative '{creative_id}' not found")
    return manifest

@app.patch("/api/manifests/{creative_id}/components/{layer_id}")
def update_component(creative_id: str, layer_id: str, update: ComponentUpdateRequest):
    """Update slot assignment or status for one component"""
    success = store.update_component(
        creative_id=creative_id,
        layer_id=layer_id, 
        update=update.model_dump()
    )
    if not success:
        raise HTTPException(status_code=404, detail="Creative or Component not found")
    return {"status": "updated"}

@app.post("/api/manifests/{creative_id}/lock")
def lock_manifest(creative_id: str, request: LockManifestRequest):
    """Lock manifest — triggers variant render queue"""
    manifest = store.get(creative_id)
    if not manifest:
        raise HTTPException(status_code=404, detail="Creative not found")
        
    unclassified = [c for c in manifest.get("components", []) if c["status"] == "unclassified"]
    if unclassified:
        raise HTTPException(status_code=400, detail=f"{len(unclassified)} components still unclassified")
        
    store.lock(creative_id, request.confirmed_by)
    return {"status": "locked", "render_triggered": False, "message": "Ready for Phase 4 Queue Integration"}

@app.post("/api/manifests/{creative_id}/unlock")
def unlock_manifest(creative_id: str):
    """Unlock manifest to allow resetting or re-classifying"""
    manifest = store.get(creative_id)
    if not manifest:
        raise HTTPException(status_code=404, detail="Creative not found")
        
    store.unlock(creative_id)
    return {"status": "unlocked"}

# --- PHASE 7 & 8: VARIANT REVIEW AND OVERRIDES ROUTES ---
from fastapi.staticfiles import StaticFiles
from dashboard.api.feedback_store import FeedbackStore, VariantFeedback
from dashboard.api.overrides_store import OverridesStore
import json

exports_path = os.getenv("EXPORTS_PATH", "./exports")
workspace_path = os.getenv("WORKSPACE_PATH", "./workspace")

# Mount directories for static file serving
app.mount("/api/exports", StaticFiles(directory=exports_path), name="exports")
app.mount("/api/workspace", StaticFiles(directory=workspace_path), name="workspace")

feedback_store = FeedbackStore(exports_path)
overrides_store = OverridesStore(exports_path)

@app.get("/api/variants/{creative_id}")
def list_variants(creative_id: str):
    """Returns a list of rendered variant images and their feedback status"""
    creative_export_dir = Path(exports_path) / creative_id
    if not creative_export_dir.exists():
        return {"variants": []}
        
    feedback_data = feedback_store.get_all_feedback(creative_id)
    variants = []
    
    # We only care about the optimized JPEGs or finalized PNGs
    variants_dict = {}
    for file in creative_export_dir.iterdir():
        if file.suffix in [".jpg", ".png"] and "layer_" not in file.stem:
            is_qa = file.stem.endswith("_qa")
            v_id = file.stem[:-3] if is_qa else file.stem
            
            if v_id not in variants_dict:
                variants_dict[v_id] = {
                    "id": v_id,
                    "filename": f"{v_id}.png", # fallback
                    "url": f"/api/exports/{creative_id}/{v_id}.png",
                    "qa_url": None,
                }
                
            if is_qa:
                variants_dict[v_id]["qa_url"] = f"/api/exports/{creative_id}/{file.name}"
            else:
                variants_dict[v_id]["filename"] = file.name
                variants_dict[v_id]["url"] = f"/api/exports/{creative_id}/{file.name}"
                
    for v_id, data in variants_dict.items():
        fb = feedback_data.get(v_id, {"status": "pending", "comment": ""})
        data["status"] = fb["status"]
        data["comment"] = fb.get("comment", "")
        variants.append(data)
            
    return {"variants": variants}

@app.post("/api/variants/{creative_id}/{variant_id}/feedback")
def submit_feedback(creative_id: str, variant_id: str, feedback: VariantFeedback):
    """Save human review feedback for a specific variant"""
    success = feedback_store.update_feedback(creative_id, variant_id, feedback)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to save feedback")
    return {"status": "success"}

@app.get("/api/variants/{creative_id}/{variant_id}/context")
def get_variant_context(creative_id: str, variant_id: str):
    """Fetch the raw layout context for the Live Editor"""
    context_file = Path(exports_path) / creative_id / f"{variant_id}_context.json"
    if not context_file.exists():
        raise HTTPException(status_code=404, detail="Context file not found")
        
    with open(context_file, "r") as f:
        base_context = json.load(f)
        
    # Replace absolute file:// paths with relative API paths so the browser can load them
    workspace_abs = os.path.abspath(workspace_path)
    for key, val in base_context.items():
        if isinstance(val, str) and val.startswith("file://"):
            # Turn file:///absolute/path/workspace/testfile/layers/img.png
            # into /api/workspace/testfile/layers/img.png
            rel_path = val.replace(f"file://{workspace_abs}", "/api/workspace")
            base_context[key] = rel_path

    overrides = overrides_store.get_variant(creative_id, variant_id)
    return {
        "context": base_context,
        "overrides": overrides
    }

@app.post("/api/variants/{creative_id}/{variant_id}/overrides")
def save_variant_overrides(creative_id: str, variant_id: str, payload: dict):
    """Save manual drag/drop annotations back to standard store"""
    overrides_store.update_variant(creative_id, variant_id, payload.get("overrides", {}))
    return {"status": "saved"}
