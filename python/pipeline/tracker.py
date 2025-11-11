import cv2
import mediapipe as mp
import numpy as np
from collections import deque
from .config import Config

class EnhancedBimanualHandTracker:
    """Enhanced tracker with fallback detection and prediction"""
    
    def __init__(self, config: Config):
        self.config = config
        self.mp_hands = mp.solutions.hands
        
        # Primary detector
        self.hands_primary = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=config.MAX_NUM_HANDS,
            min_detection_confidence=config.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=config.MIN_TRACKING_CONFIDENCE
        )
        
        # Fallback detector
        self.hands_fallback = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=config.MAX_NUM_HANDS,
            min_detection_confidence=0.4,
            min_tracking_confidence=0.3
        )
        
        # Hand identity tracking
        self.prev_left_hand = None
        self.prev_right_hand = None
        
        # Track recent detections
        self.left_hand_history = deque(maxlen=10)
        self.right_hand_history = deque(maxlen=10)
        
        # Prediction counter
        self.left_prediction_frames = 0
        self.right_prediction_frames = 0
    
    def _calculate_hand_center(self, landmarks):
        """Calculate center of hand (palm area)"""
        wrist = landmarks[0]
        middle_base = landmarks[9]
        center_x = (wrist['x'] + middle_base['x']) / 2
        center_y = (wrist['y'] + middle_base['y']) / 2
        center_z = (wrist['z'] + middle_base['z']) / 2
        return np.array([center_x, center_y, center_z])
    
    def _predict_hand_position(self, hand_history):
        """Predict hand position based on recent trajectory using linear extrapolation"""
        if len(hand_history) < 2:
            return None
        
        recent = list(hand_history)[-3:]  # Last 3 frames
        
        if len(recent) < 2:
            return recent[-1]
        
        # Calculate velocity from recent frames
        centers = [h['center'] for h in recent]
        dt = 1.0
        
        # Average velocity from recent movements
        velocities = []
        for i in range(1, len(centers)):
            v = (centers[i] - centers[i-1]) / dt
            velocities.append(v)
        
        avg_velocity = np.mean(velocities, axis=0)
        
        # Extrapolate position
        predicted_center = centers[-1] + avg_velocity
        
        # Create predicted hand data
        predicted = recent[-1].copy()
        predicted['center'] = predicted_center
        predicted['confidence'] = predicted['confidence'] * 0.3  # Much lower confidence
        predicted['is_predicted'] = True
        
        # Update landmarks with predicted center (approximate)
        center_offset = predicted_center - recent[-1]['center']
        predicted_landmarks = []
        for lm in predicted['landmarks']:
            predicted_landmarks.append({
                'x': lm['x'] + center_offset[0],
                'y': lm['y'] + center_offset[1],
                'z': lm['z'] + center_offset[2],
                'visibility': lm['visibility'] * 0.3
            })
        predicted['landmarks'] = predicted_landmarks
        
        return predicted
    
    def _assign_hand_identity(self, detected_hands, use_prediction=False):
        """Assign left/right identity to detected hands with prediction fallback"""
        
        # No detection - try prediction
        if not detected_hands:
            if use_prediction:
                left_pred = None
                right_pred = None
                
                # Predict left hand
                if (len(self.left_hand_history) >= 2 and 
                    self.left_prediction_frames < self.config.PREDICTION_MAX_FRAMES):
                    left_pred = self._predict_hand_position(self.left_hand_history)
                    if left_pred:
                        self.left_prediction_frames += 1
                
                # Predict right hand
                if (len(self.right_hand_history) >= 2 and 
                    self.right_prediction_frames < self.config.PREDICTION_MAX_FRAMES):
                    right_pred = self._predict_hand_position(self.right_hand_history)
                    if right_pred:
                        self.right_prediction_frames += 1
                
                return left_pred, right_pred
            
            return None, None
        
        # Reset prediction counters when we have detections
        self.left_prediction_frames = 0
        self.right_prediction_frames = 0
        
        hands_data = []
        for hand_landmarks, handedness in detected_hands:
            landmarks = []
            for lm in hand_landmarks.landmark:
                landmarks.append({
                    'x': lm.x, 'y': lm.y, 'z': lm.z,
                    'visibility': lm.visibility
                })
            
            center = self._calculate_hand_center(landmarks)
            hands_data.append({
                'landmarks': landmarks,
                'center': center,
                'mediapipe_label': handedness.classification[0].label,
                'confidence': handedness.classification[0].score,
                'is_predicted': False
            })
        
        # Single hand case - assign based on spatial position and history
        if len(hands_data) == 1:
            hand = hands_data[0]
            
            # Calculate spatial scores
            spatial_score_left = 0
            spatial_score_right = 0
            
            # Position-based scoring (left side = left hand)
            if hand['center'][0] < 0.5:
                spatial_score_left += 2
            else:
                spatial_score_right += 2
            
            # History-based scoring
            if len(self.left_hand_history) > 0:
                dist_to_left = np.linalg.norm(
                    hand['center'] - self.left_hand_history[-1]['center']
                )
                if dist_to_left < self.config.HAND_IDENTITY_DISTANCE_THRESHOLD:
                    spatial_score_left += 3
            
            if len(self.right_hand_history) > 0:
                dist_to_right = np.linalg.norm(
                    hand['center'] - self.right_hand_history[-1]['center']
                )
                if dist_to_right < self.config.HAND_IDENTITY_DISTANCE_THRESHOLD:
                    spatial_score_right += 3
            
            # Assign based on highest score
            if spatial_score_left > spatial_score_right:
                hand['assigned_label'] = 'Left'
                self.left_hand_history.append(hand)
                
                # Try to predict right hand
                right_pred = None
                if use_prediction and len(self.right_hand_history) >= 2:
                    right_pred = self._predict_hand_position(self.right_hand_history)
                
                return hand, right_pred
            else:
                hand['assigned_label'] = 'Right'
                self.right_hand_history.append(hand)
                
                # Try to predict left hand
                left_pred = None
                if use_prediction and len(self.left_hand_history) >= 2:
                    left_pred = self._predict_hand_position(self.left_hand_history)
                
                return left_pred, hand
        
        # Two hands case - sort by x-position
        elif len(hands_data) == 2:
            hands_data.sort(key=lambda h: h['center'][0])
            left_hand = hands_data[0]
            right_hand = hands_data[1]
            
            # Check for hand swaps using history
            if len(self.left_hand_history) > 0 and len(self.right_hand_history) > 0:
                left_to_prev_left = np.linalg.norm(
                    left_hand['center'] - self.left_hand_history[-1]['center']
                )
                left_to_prev_right = np.linalg.norm(
                    left_hand['center'] - self.right_hand_history[-1]['center']
                )
                
                # If closer to opposite hand, they might have crossed
                if left_to_prev_right < left_to_prev_left:
                    left_hand, right_hand = right_hand, left_hand
            
            left_hand['assigned_label'] = 'Left'
            right_hand['assigned_label'] = 'Right'
            
            self.left_hand_history.append(left_hand)
            self.right_hand_history.append(right_hand)
            
            return left_hand, right_hand
        
        return None, None
    
    def process_video(self, video_path: str):
        """Process video and extract hand tracking data"""
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"📹 Video: {total_frames} frames @ {fps} FPS ({width}x{height})")
        
        tracking_data = []
        frame_idx = 0
        
        left_detected = 0
        right_detected = 0
        both_detected = 0
        left_predicted = 0
        right_predicted = 0
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            timestamp = frame_idx / fps
            
            # Try primary detector
            results = self.hands_primary.process(rgb_frame)
            
            # Fallback if needed
            if not results.multi_hand_landmarks or len(results.multi_hand_landmarks) < 2:
                results_fallback = self.hands_fallback.process(rgb_frame)
                if results_fallback.multi_hand_landmarks:
                    if not results.multi_hand_landmarks or \
                       len(results_fallback.multi_hand_landmarks) > len(results.multi_hand_landmarks):
                        results = results_fallback
            
            frame_data = {
                'frame': frame_idx,
                'timestamp': timestamp,
                'left_hand': None,
                'right_hand': None,
                'tracking_quality': 'no_hands'
            }
            
            if results.multi_hand_landmarks:
                detected_hands = list(zip(
                    results.multi_hand_landmarks,
                    results.multi_handedness
                ))
                
                left_hand, right_hand = self._assign_hand_identity(
                    detected_hands, 
                    use_prediction=self.config.USE_PREDICTION
                )
            else:
                # No detection - try prediction
                left_hand, right_hand = self._assign_hand_identity(
                    [], 
                    use_prediction=self.config.USE_PREDICTION
                )
            
            # Store results
            if left_hand:
                frame_data['left_hand'] = {
                    'landmarks': left_hand['landmarks'],
                    'confidence': left_hand['confidence'],
                    'center': left_hand['center'].tolist(),
                    'is_predicted': left_hand.get('is_predicted', False)
                }
                if left_hand.get('is_predicted', False):
                    left_predicted += 1
                else:
                    left_detected += 1
            
            if right_hand:
                frame_data['right_hand'] = {
                    'landmarks': right_hand['landmarks'],
                    'confidence': right_hand['confidence'],
                    'center': right_hand['center'].tolist(),
                    'is_predicted': right_hand.get('is_predicted', False)
                }
                if right_hand.get('is_predicted', False):
                    right_predicted += 1
                else:
                    right_detected += 1
            
            # Determine tracking quality
            if left_hand and right_hand:
                if left_hand.get('is_predicted') or right_hand.get('is_predicted'):
                    frame_data['tracking_quality'] = 'partial_predicted'
                else:
                    frame_data['tracking_quality'] = 'both_hands'
                    both_detected += 1
            elif left_hand or right_hand:
                frame_data['tracking_quality'] = 'single_hand'
            
            tracking_data.append(frame_data)
            
            if frame_idx % 30 == 0:
                print(f"Processing: {frame_idx}/{total_frames} frames", end='\r')
            
            frame_idx += 1
        
        cap.release()
        
        quality_metrics = {
            'total_frames': total_frames,
            'left_hand_detection_rate': left_detected / total_frames,
            'right_hand_detection_rate': right_detected / total_frames,
            'both_hands_detection_rate': both_detected / total_frames,
            'left_predicted_frames': left_predicted,
            'right_predicted_frames': right_predicted,
            'fps': fps,
            'resolution': {'width': width, 'height': height}
        }
        
        print(f"\n✅ Processed {frame_idx} frames!")
        print(f"   Left: {left_detected} detected + {left_predicted} predicted")
        print(f"   Right: {right_detected} detected + {right_predicted} predicted")
        print(f"   Both: {both_detected} frames")
        
        return tracking_data, quality_metrics