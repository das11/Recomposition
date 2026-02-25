import subprocess
import argparse
import time
from pathlib import Path
import os
import signal
import sys

def main():
    parser = argparse.ArgumentParser(description="Run Phase 3: Designer GUI Dashboard")
    args = parser.parse_args()
    
    workspace = Path("./workspace").resolve()
    api_dir = Path("./dashboard").resolve()
    ui_dir = Path("./dashboard/frontend").resolve()
    
    print("--- Phase 3: Designer UI Control Room ---")
    
    if not api_dir.exists() or not ui_dir.exists():
        print("Error: Could not find dashboard directories.")
        sys.exit(1)

    # We need to start two processes: FastAPI backend on port 8000, and Next.js on port 3000
    
    print(f"1. Starting FastAPI Backend (Port 8000)...")
    print(f"   Workspace mounted: {workspace}")
    
    env = os.environ.copy()
    env["WORKSPACE_PATH"] = str(workspace)
    env["PYTHONPATH"] = str(Path(".").resolve())
    
    # We use uvicorn to run the api module
    backend_proc = subprocess.Popen(
        ["uv", "run", "uvicorn", "dashboard.api.manifest_api:app", "--port", "8000", "--reload"],
        env=env,
        stdout=sys.stdout,
        stderr=sys.stderr,
        start_new_session=True
    )

    print("\n2. Starting Next.js UI Frontend (Port 3000)...")
    
    ui_proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=ui_dir,
        stdout=sys.stdout,
        stderr=sys.stderr,
        start_new_session=True
    )
    
    print("\n=======================================================")
    print("Dashboard is starting! It may take a moment to compile.")
    print("→ Open your browser to: http://localhost:3000")
    print("Press Ctrl+C to stop both servers.")
    print("=======================================================\n")
    
    def signal_handler(sig, frame):
        print("\nShutting down servers...")
        try:
            os.killpg(os.getpgid(backend_proc.pid), signal.SIGTERM)
        except Exception:
            pass
        try:
            os.killpg(os.getpgid(ui_proc.pid), signal.SIGTERM)
        except Exception:
            pass
        sys.exit(0)
        
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        backend_proc.wait()
    except KeyboardInterrupt:
        signal_handler(None, None)

if __name__ == "__main__":
    main()
