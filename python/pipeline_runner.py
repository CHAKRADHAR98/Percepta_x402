import os
import sys
import tempfile
import requests
from pathlib import Path
from dotenv import load_dotenv

from pipeline.config import Config
from pipeline.tracker import EnhancedBimanualHandTracker
from pipeline.features import EgocentricFeatureExtractor
from pipeline.transform import EgocentricCoordinateTransformer
from pipeline.quality import QualityAnalyzer
from pipeline.exporter import DataExporter
from ipfs_uploader import IPFSUploader

load_dotenv()

def download_video(video_url: str) -> str:
    """Download video from URL"""
    print(f"📥 Downloading video from {video_url[:50]}...")
    
    response = requests.get(video_url, stream=True, timeout=60)
    response.raise_for_status()
    
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                tmp.write(chunk)
        temp_path = tmp.name
    
    print(f"✅ Downloaded to {temp_path}")
    return temp_path

def run_percepta_pipeline(video_url: str, task_type: str, task_category: str):
    """
    Run the COMPLETE Percepta pipeline
    NO MOCKS - ALL REAL PROCESSING
    """
    
    try:
        print("\n" + "="*70)
        print("PERCEPTA PIPELINE - PRODUCTION MODE")
        print("="*70)
        
        # Initialize ALL components
        config = Config()
        tracker = EnhancedBimanualHandTracker(config)
        feature_extractor = EgocentricFeatureExtractor(config)
        transformer = EgocentricCoordinateTransformer(config)
        quality_analyzer = QualityAnalyzer(config)
        exporter = DataExporter()
        ipfs_uploader = IPFSUploader()
        
        # 1. Download video
        if video_url.startswith('http'):
            video_path = download_video(video_url)
        else:
            video_path = video_url
        
        # 2. Hand tracking with prediction
        print("\n🤖 STEP 1: Bimanual hand tracking...")
        tracking_data, tracking_metrics = tracker.process_video(video_path)
        
        # 3. Feature extraction
        print("\n🔍 STEP 2: Extracting 7-DOF features...")
        features = feature_extractor.extract_features(tracking_data)
        
        # 4. Transform to robot space
        print("\n🔄 STEP 3: Transforming to robot workspace...")
        actions = transformer.transform_to_robot_space(features)
        
        # 5. Interpolate missing frames
        print("\n🔗 STEP 4: Interpolating missing frames...")
        actions_interpolated = transformer.interpolate_missing_frames(actions)
        
        # 6. Smooth trajectories
        print("\n✨ STEP 5: Smoothing trajectories (Savitzky-Golay)...")
        actions_smoothed = transformer.smooth_actions(actions_interpolated)
        
        # 7. Quality analysis with physics validation
        print("\n📊 STEP 6: Quality analysis...")
        quality_report = quality_analyzer.analyze_quality(
            actions_smoothed, 
            tracking_metrics
        )
        
        # 8. Export data
        print("\n📦 STEP 7: Exporting data...")
        numpy_array = exporter.export_numpy(actions_smoothed)
        print(f"   NumPy shape: {numpy_array.shape}")
        
        # 9. Prepare complete output
        output_data = exporter.export_json(actions_smoothed, {
            'task_type': task_type,
            'task_category': task_category,
            'tracking_metrics': tracking_metrics,
            'quality_report': quality_report,
            'data_shape': list(numpy_array.shape)
        })
        
        # 10. Upload to IPFS
        print("\n☁️  STEP 8: Uploading to IPFS...")
        ipfs_hash = ipfs_uploader.upload_json(
            output_data,
            f"{task_type}_{task_category}_percepta_output.json"
        )
        
        trajectory_url = ipfs_uploader.get_gateway_url(ipfs_hash)
        
        # Cleanup
        if video_url.startswith('http'):
            os.remove(video_path)
        
        print("\n" + "="*70)
        print("✅ PIPELINE COMPLETE!")
        print("="*70)
        print(f"📊 Quality Score: {quality_report['quality_score']:.1f}/100")
        print(f"☁️  IPFS Hash: {ipfs_hash}")
        print(f"🔗 URL: {trajectory_url}")
        print("="*70 + "\n")
        
        return {
            'success': True,
            'ipfs_hash': ipfs_hash,
            'quality_score': quality_report['quality_score'],
            'trajectory_url': trajectory_url,
            'metadata': {
                'task_type': task_type,
                'task_category': task_category,
                'tracking_metrics': tracking_metrics,
                'quality_report': quality_report,
                'data_shape': list(numpy_array.shape)
            }
        }
        
    except Exception as e:
        print(f"\n❌ Pipeline failed: {str(e)}")
        import traceback
        traceback.print_exc()
        raise
