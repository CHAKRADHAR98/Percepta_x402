import os

class Config:
    """Configuration for the egocentric hand tracking pipeline"""
    
    # MediaPipe settings
    MAX_NUM_HANDS = 2
    MIN_DETECTION_CONFIDENCE = 0.7
    MIN_TRACKING_CONFIDENCE = 0.5
    USE_FALLBACK_DETECTOR = True
    USE_PREDICTION = True
    PREDICTION_MAX_FRAMES = 15
    
    # Interpolation
    INTERPOLATION_MAX_GAP = 15
    INTERPOLATION_METHOD = 'cubic'
    
    # Egocentric camera settings
    CAMERA_HEIGHT_FROM_GROUND = 1.6
    CAMERA_TILT_ANGLE = 10
    
    # Robot workspace settings (meters)
    WORKSPACE_WIDTH = 1.2
    WORKSPACE_HEIGHT = 0.8
    WORKSPACE_DEPTH = 0.6
    
    # Workspace origin offset
    WORKSPACE_OFFSET_X = 0.0
    WORKSPACE_OFFSET_Y = 0.3
    WORKSPACE_OFFSET_Z = -0.4
    
    # Gripper thresholds
    GRIPPER_OPEN_THRESHOLD = 0.08
    GRIPPER_CLOSED_THRESHOLD = 0.04
    
    # Quality control
    MIN_HAND_CONFIDENCE = 0.6
    MAX_VELOCITY_THRESHOLD = 3.0
    MAX_ACCELERATION_THRESHOLD = 10.0
    MIN_TRACKING_DURATION = 5
    
    # Smoothing
    SMOOTHING_WINDOW = 5
    
    # Hand identity tracking
    HAND_IDENTITY_DISTANCE_THRESHOLD = 0.3
    
    # Output settings
    OUTPUT_DIR = "output"
    TEMP_DIR = "temp"
    
    def __init__(self):
        """Create output directories"""
        os.makedirs(self.OUTPUT_DIR, exist_ok=True)
        os.makedirs(self.TEMP_DIR, exist_ok=True)