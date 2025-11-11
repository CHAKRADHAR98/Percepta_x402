import numpy as np
from scipy.signal import savgol_filter
from .config import Config

class EgocentricCoordinateTransformer:
    """Transform egocentric coordinates to robot workspace"""
    
    def __init__(self, config: Config):
        self.config = config
        
        # Camera tilt transformation matrix
        tilt_rad = np.radians(config.CAMERA_TILT_ANGLE)
        self.tilt_matrix = np.array([
            [1, 0, 0],
            [0, np.cos(tilt_rad), -np.sin(tilt_rad)],
            [0, np.sin(tilt_rad), np.cos(tilt_rad)]
        ])
    
    def _transform_hand_to_robot_space(self, hand_features):
        """Transform single hand to robot workspace"""
        if hand_features is None:
            return None
        
        # Normalize coordinates
        norm_x = hand_features['palm_x'] - 0.5
        norm_y = hand_features['palm_y'] - 0.5
        norm_z = hand_features['palm_z']
        
        # Apply camera tilt
        camera_coords = np.array([norm_x, norm_y, norm_z])
        tilted_coords = self.tilt_matrix @ camera_coords
        
        # Map to robot workspace
        x_robot = tilted_coords[0] * self.config.WORKSPACE_WIDTH + \
                  self.config.WORKSPACE_OFFSET_X
        y_robot = -tilted_coords[2] * self.config.WORKSPACE_HEIGHT + \
                  self.config.WORKSPACE_OFFSET_Y
        z_robot = -tilted_coords[1] * self.config.WORKSPACE_DEPTH + \
                  self.config.WORKSPACE_OFFSET_Z
        
        # Adjust orientation
        roll_robot = hand_features['roll']
        pitch_robot = hand_features['pitch'] - np.radians(self.config.CAMERA_TILT_ANGLE)
        yaw_robot = hand_features['yaw']
        
        return {
            'x': x_robot,
            'y': y_robot,
            'z': z_robot,
            'roll': roll_robot,
            'pitch': pitch_robot,
            'yaw': yaw_robot,
            'gripper': hand_features['gripper'],
            'confidence': hand_features['confidence']
        }
    
    def transform_to_robot_space(self, features):
        """Transform all features to robot space"""
        robot_actions = []
        
        for feat in features:
            left_robot = self._transform_hand_to_robot_space(feat['left_hand'])
            right_robot = self._transform_hand_to_robot_space(feat['right_hand'])
            
            robot_actions.append({
                'timestamp': feat['timestamp'],
                'frame': feat['frame'],
                'left_hand': left_robot,
                'right_hand': right_robot,
                'tracking_quality': feat['tracking_quality']
            })
        
        print(f"✅ Transformed {len(robot_actions)} actions to robot space")
        return robot_actions
    
    def interpolate_missing_frames(self, actions):
        """Interpolate missing hand data using linear interpolation"""
        
        def interpolate_hand(hand_data_list):
            """Interpolate missing data for one hand"""
            result = hand_data_list.copy()
            
            # Find valid indices
            valid_indices = [i for i, h in enumerate(hand_data_list) if h is not None]
            if len(valid_indices) < 2:
                return result
            
            # Interpolate between valid frames
            for i in range(len(valid_indices) - 1):
                start_idx = valid_indices[i]
                end_idx = valid_indices[i + 1]
                gap_size = end_idx - start_idx - 1
                
                # Only interpolate small gaps
                if gap_size > 0 and gap_size <= self.config.INTERPOLATION_MAX_GAP:
                    start_data = hand_data_list[start_idx]
                    end_data = hand_data_list[end_idx]
                    
                    keys = ['x', 'y', 'z', 'roll', 'pitch', 'yaw', 'gripper']
                    
                    # Linear interpolation
                    for j in range(1, gap_size + 1):
                        alpha = j / (gap_size + 1)
                        interpolated = {}
                        
                        for key in keys:
                            interpolated[key] = (1 - alpha) * start_data[key] + \
                                              alpha * end_data[key]
                        
                        interpolated['confidence'] = min(
                            start_data['confidence'],
                            end_data['confidence']
                        ) * 0.5  # Lower confidence for interpolated data
                        
                        result[start_idx + j] = interpolated
            
            return result
        
        # Extract hand trajectories
        left_hands = [a['left_hand'] for a in actions]
        right_hands = [a['right_hand'] for a in actions]
        
        # Interpolate each hand
        left_interpolated = interpolate_hand(left_hands)
        right_interpolated = interpolate_hand(right_hands)
        
        # Count interpolated frames
        left_interp_count = sum(1 for l1, l2 in zip(left_hands, left_interpolated)
                               if l1 is None and l2 is not None)
        right_interp_count = sum(1 for r1, r2 in zip(right_hands, right_interpolated)
                                if r1 is None and r2 is not None)
        
        # Rebuild actions
        interpolated_actions = []
        for i, action in enumerate(actions):
            interpolated_actions.append({
                'timestamp': action['timestamp'],
                'frame': action['frame'],
                'left_hand': left_interpolated[i],
                'right_hand': right_interpolated[i],
                'tracking_quality': action['tracking_quality']
            })
        
        print(f"✅ Interpolated {left_interp_count} left hand frames, "
              f"{right_interp_count} right hand frames")
        
        return interpolated_actions
    
    def smooth_actions(self, actions, window_size=None):
        """Apply Savitzky-Golay smoothing to trajectories"""
        if window_size is None:
            window_size = self.config.SMOOTHING_WINDOW
        
        if len(actions) < window_size:
            print("⚠️  Not enough frames for smoothing")
            return actions
        
        def smooth_hand_trajectory(hand_data_list):
            """Smooth a single hand's trajectory"""
            # Find valid indices
            valid_indices = [i for i, h in enumerate(hand_data_list) if h is not None]
            
            if len(valid_indices) < window_size:
                return hand_data_list
            
            keys = ['x', 'y', 'z', 'roll', 'pitch', 'yaw', 'gripper']
            smoothed_data = [None] * len(hand_data_list)
            
            # Extract continuous segments
            segments = []
            current_segment = [valid_indices[0]]
            
            for i in range(1, len(valid_indices)):
                if valid_indices[i] - valid_indices[i-1] == 1:
                    current_segment.append(valid_indices[i])
                else:
                    if len(current_segment) >= window_size:
                        segments.append(current_segment)
                    current_segment = [valid_indices[i]]
            
            if len(current_segment) >= window_size:
                segments.append(current_segment)
            
            # Smooth each segment
            for segment in segments:
                for key in keys:
                    values = np.array([hand_data_list[i][key] for i in segment])
                    
                    # Apply Savitzky-Golay filter
                    if len(values) >= window_size:
                        try:
                            smoothed_values = savgol_filter(
                                values, 
                                window_length=window_size,
                                polyorder=min(3, window_size - 1)
                            )
                            
                            # Store smoothed values
                            for j, idx in enumerate(segment):
                                if smoothed_data[idx] is None:
                                    smoothed_data[idx] = hand_data_list[idx].copy()
                                smoothed_data[idx][key] = smoothed_values[j]
                        except:
                            # Fallback to moving average
                            kernel = np.ones(window_size) / window_size
                            smoothed_values = np.convolve(values, kernel, mode='same')
                            
                            for j, idx in enumerate(segment):
                                if smoothed_data[idx] is None:
                                    smoothed_data[idx] = hand_data_list[idx].copy()
                                smoothed_data[idx][key] = smoothed_values[j]
            
            # Fill unsmoothed frames with original data
            for i in range(len(smoothed_data)):
                if smoothed_data[i] is None:
                    smoothed_data[i] = hand_data_list[i]
            
            return smoothed_data
        
        # Extract trajectories
        left_hands = [a['left_hand'] for a in actions]
        right_hands = [a['right_hand'] for a in actions]
        
        # Smooth each hand
        left_smoothed = smooth_hand_trajectory(left_hands)
        right_smoothed = smooth_hand_trajectory(right_hands)
        
        # Rebuild actions
        smoothed_actions = []
        for i, action in enumerate(actions):
            smoothed_actions.append({
                'timestamp': action['timestamp'],
                'frame': action['frame'],
                'left_hand': left_smoothed[i],
                'right_hand': right_smoothed[i],
                'tracking_quality': action['tracking_quality']
            })
        
        print(f"✅ Applied Savitzky-Golay smoothing (window={window_size})")
        return smoothed_actions