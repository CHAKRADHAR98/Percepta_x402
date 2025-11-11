import numpy as np
from .config import Config

class EgocentricFeatureExtractor:
    """Extract robot-relevant features from hand tracking"""
    
    WRIST = 0
    THUMB_TIP = 4
    INDEX_TIP = 8
    MIDDLE_TIP = 12
    INDEX_MCP = 5
    MIDDLE_MCP = 9
    
    def __init__(self, config: Config):
        self.config = config
    
    def _extract_hand_features(self, hand_data, hand_label):
        """Extract 7-DOF features for one hand"""
        if hand_data is None:
            return None
        
        landmarks = hand_data['landmarks']
        confidence = hand_data['confidence']
        
        wrist = landmarks[self.WRIST]
        thumb_tip = landmarks[self.THUMB_TIP]
        index_tip = landmarks[self.INDEX_TIP]
        middle_tip = landmarks[self.MIDDLE_TIP]
        index_mcp = landmarks[self.INDEX_MCP]
        middle_mcp = landmarks[self.MIDDLE_MCP]
        
        # Palm position
        palm_x = (wrist['x'] + index_mcp['x'] + middle_mcp['x']) / 3
        palm_y = (wrist['y'] + index_mcp['y'] + middle_mcp['y']) / 3
        palm_z = (wrist['z'] + index_mcp['z'] + middle_mcp['z']) / 3
        
        # Gripper state (thumb-index distance)
        gripper_dist = np.sqrt(
            (thumb_tip['x'] - index_tip['x'])**2 +
            (thumb_tip['y'] - index_tip['y'])**2 +
            (thumb_tip['z'] - index_tip['z'])**2
        )
        
        if gripper_dist > self.config.GRIPPER_OPEN_THRESHOLD:
            gripper_state = 1.0
        elif gripper_dist < self.config.GRIPPER_CLOSED_THRESHOLD:
            gripper_state = 0.0
        else:
            gripper_state = (gripper_dist - self.config.GRIPPER_CLOSED_THRESHOLD) / \
                           (self.config.GRIPPER_OPEN_THRESHOLD - self.config.GRIPPER_CLOSED_THRESHOLD)
        
        # Orientation (roll, pitch, yaw)
        dx = middle_tip['x'] - wrist['x']
        dy = middle_tip['y'] - wrist['y']
        dz = middle_tip['z'] - wrist['z']
        
        pitch = np.arctan2(dz, np.sqrt(dx**2 + dy**2))
        yaw = np.arctan2(dy, dx)
        
        thumb_base = landmarks[1]
        pinky_base = landmarks[17]
        roll_dx = pinky_base['x'] - thumb_base['x']
        roll_dy = pinky_base['y'] - thumb_base['y']
        roll = np.arctan2(roll_dy, roll_dx)
        
        return {
            'palm_x': palm_x,
            'palm_y': palm_y,
            'palm_z': palm_z,
            'roll': roll,
            'pitch': pitch,
            'yaw': yaw,
            'gripper': gripper_state,
            'confidence': confidence,
            'hand_label': hand_label
        }
    
    def extract_features(self, tracking_data):
        """Extract features from all frames"""
        features = []
        
        for frame_data in tracking_data:
            left_features = self._extract_hand_features(
                frame_data['left_hand'], 'Left'
            )
            right_features = self._extract_hand_features(
                frame_data['right_hand'], 'Right'
            )
            
            features.append({
                'timestamp': frame_data['timestamp'],
                'frame': frame_data['frame'],
                'left_hand': left_features,
                'right_hand': right_features,
                'tracking_quality': frame_data['tracking_quality']
            })
        
        print(f"✅ Extracted features for {len(features)} frames")
        return features