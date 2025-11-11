from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import cv2
import requests
import tempfile
from dotenv import load_dotenv

from pipeline_runner import run_percepta_pipeline

load_dotenv()

app = FastAPI(title="Percepta Pipeline API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Models
# ============================================================================

class VideoMetadataRequest(BaseModel):
    video_url: str

class ProcessVideoRequest(BaseModel):
    video_url: str
    task_type: str
    task_category: str = "General"

# ============================================================================
# Routes
# ============================================================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "percepta-pipeline",
        "version": "1.0.0"
    }

@app.post("/video-metadata")
def get_video_metadata(request: VideoMetadataRequest):
    """Get video duration and metadata for price calculation"""
    try:
        # Download video if URL
        if request.video_url.startswith('http'):
            response = requests.get(request.video_url, stream=True, timeout=60)
            response.raise_for_status()
            
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp:
                for chunk in response.iter_content(chunk_size=8192):
                    tmp.write(chunk)
                video_path = tmp.name
        else:
            video_path = request.video_url
        
        # Get video info
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise HTTPException(status_code=400, detail="Could not open video")
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration_seconds = frame_count / fps if fps > 0 else 0
        
        cap.release()
        
        # Cleanup
        if request.video_url.startswith('http'):
            os.remove(video_path)
        
        return {
            "duration_seconds": duration_seconds,
            "fps": fps,
            "frame_count": frame_count,
            "resolution": {
                "width": width,
                "height": height
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/process-video")
def process_video(request: ProcessVideoRequest):
    """Process video with full Percepta pipeline"""
    try:
        print(f"\n{'='*70}")
        print(f"🐍 PYTHON API: NEW REQUEST")
        print(f"{'='*70}")
        print(f"📹 Video: {request.video_url}")
        print(f"🎯 Task: {request.task_type}")
        print(f"📂 Category: {request.task_category}")
        print(f"{'='*70}\n")
        
        # Run complete pipeline (NO MOCKS)
        result = run_percepta_pipeline(
            video_url=request.video_url,
            task_type=request.task_type,
            task_category=request.task_category
        )
        
        return result
        
    except Exception as e:
        print(f"\n❌ API error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
