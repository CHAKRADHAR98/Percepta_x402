import numpy as np
import json
from pathlib import Path

class DataExporter:
    """Export trajectory data in multiple formats"""
    
    def export_numpy(self, actions):
        """Export as NumPy array for ML training"""
        rows = []
        
        for action in actions:
            # Left hand (7 DOF)
            if action['left_hand']:
                lh = action['left_hand']
                left_data = [lh['x'], lh['y'], lh['z'], lh['roll'],
                            lh['pitch'], lh['yaw'], lh['gripper']]
            else:
                left_data = [0.0] * 7
            
            # Right hand (7 DOF)
            if action['right_hand']:
                rh = action['right_hand']
                right_data = [rh['x'], rh['y'], rh['z'], rh['roll'],
                             rh['pitch'], rh['yaw'], rh['gripper']]
            else:
                right_data = [0.0] * 7
            
            # [timestamp, left_hand(7), right_hand(7)]
            row = [action['timestamp']] + left_data + right_data
            rows.append(row)
        
        return np.array(rows, dtype=np.float32)
    
    def export_json(self, actions, metadata):
        """Export as JSON with metadata"""
        return {
            'metadata': metadata,
            'actions': [
                {
                    'timestamp': action['timestamp'],
                    'frame': action['frame'],
                    'left_hand': action['left_hand'],
                    'right_hand': action['right_hand'],
                    'tracking_quality': action['tracking_quality']
                }
                for action in actions
            ]
        }