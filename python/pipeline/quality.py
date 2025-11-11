import numpy as np
from .config import Config

class QualityAnalyzer:
    """Comprehensive quality analysis with physics validation"""
    
    def __init__(self, config: Config):
        self.config = config
    
    def analyze_quality(self, actions, tracking_metrics):
        """Perform complete quality analysis"""
        print("\n" + "="*70)
        print("QUALITY ANALYSIS")
        print("="*70)
        
        # Physics validation
        physics_issues = self._validate_physics(actions)
        
        # Confidence analysis
        confidence_analysis = self._analyze_confidence(actions)
        
        # Calculate quality score
        quality_score = self._calculate_quality_score(
            tracking_metrics,
            physics_issues,
            confidence_analysis
        )
        
        # Generate recommendations
        recommendations = self._generate_recommendations(
            quality_score,
            tracking_metrics,
            physics_issues,
            confidence_analysis
        )
        
        quality_report = {
            'quality_score': quality_score,
            'tracking_metrics': tracking_metrics,
            'physics_issues': physics_issues,
            'confidence_analysis': confidence_analysis,
            'recommendations': recommendations
        }
        
        print(f"\n📊 Quality Score: {quality_score:.1f}/100")
        
        if quality_score >= 80:
            print("✅ EXCELLENT - Ready for training")
        elif quality_score >= 60:
            print("⚠️  GOOD - Minor issues")
        elif quality_score >= 40:
            print("⚠️  FAIR - Review recommended")
        else:
            print("❌ POOR - Re-recording recommended")
        
        return quality_report
    
    def _validate_physics(self, actions):
        """Validate physical plausibility of movements"""
        issues = {
            'impossible_velocities': [],
            'impossible_accelerations': [],
            'teleportation_events': []
        }
        
        def check_hand_physics(hand_actions, hand_label):
            """Check physics for one hand"""
            valid_actions = [a for a in hand_actions if a is not None]
            
            if len(valid_actions) < 3:
                return
            
            dt = 1.0 / 30.0  # Assume 30 FPS
            
            for i in range(1, len(valid_actions)):
                prev = valid_actions[i-1]
                curr = valid_actions[i]
                
                # Calculate velocity
                dx = curr['x'] - prev['x']
                dy = curr['y'] - prev['y']
                dz = curr['z'] - prev['z']
                velocity = np.sqrt(dx**2 + dy**2 + dz**2) / dt
                
                # Check for impossible velocity
                if velocity > self.config.MAX_VELOCITY_THRESHOLD:
                    issues['impossible_velocities'].append({
                        'hand': hand_label,
                        'frame': i,
                        'velocity': float(velocity)
                    })
                
                # Check for teleportation (sudden jumps)
                distance = np.sqrt(dx**2 + dy**2 + dz**2)
                if distance > 0.5:  # 50cm jump
                    issues['teleportation_events'].append({
                        'hand': hand_label,
                        'frame': i,
                        'distance': float(distance)
                    })
                
                # Calculate acceleration
                if i >= 2:
                    prev_prev = valid_actions[i-2]
                    
                    v1 = np.array([
                        (prev['x'] - prev_prev['x']) / dt,
                        (prev['y'] - prev_prev['y']) / dt,
                        (prev['z'] - prev_prev['z']) / dt
                    ])
                    
                    v2 = np.array([
                        (curr['x'] - prev['x']) / dt,
                        (curr['y'] - prev['y']) / dt,
                        (curr['z'] - prev['z']) / dt
                    ])
                    
                    acceleration = np.linalg.norm((v2 - v1) / dt)
                    
                    if acceleration > self.config.MAX_ACCELERATION_THRESHOLD:
                        issues['impossible_accelerations'].append({
                            'hand': hand_label,
                            'frame': i,
                            'acceleration': float(acceleration)
                        })
        
        # Check both hands
        left_actions = [a['left_hand'] for a in actions]
        right_actions = [a['right_hand'] for a in actions]
        
        check_hand_physics(left_actions, 'Left')
        check_hand_physics(right_actions, 'Right')
        
        print(f"\n🔬 Physics Validation:")
        print(f"   Impossible velocities: {len(issues['impossible_velocities'])}")
        print(f"   Impossible accelerations: {len(issues['impossible_accelerations'])}")
        print(f"   Teleportation events: {len(issues['teleportation_events'])}")
        
        return issues
    
    def _analyze_confidence(self, actions):
        """Analyze tracking confidence"""
        left_confidences = []
        right_confidences = []
        
        for action in actions:
            if action['left_hand'] is not None:
                left_confidences.append(action['left_hand']['confidence'])
            if action['right_hand'] is not None:
                right_confidences.append(action['right_hand']['confidence'])
        
        analysis = {
            'left_hand': {
                'mean_confidence': float(np.mean(left_confidences)) if left_confidences else 0,
                'min_confidence': float(np.min(left_confidences)) if left_confidences else 0,
                'low_confidence_frames': sum(1 for c in left_confidences 
                                            if c < self.config.MIN_HAND_CONFIDENCE)
            },
            'right_hand': {
                'mean_confidence': float(np.mean(right_confidences)) if right_confidences else 0,
                'min_confidence': float(np.min(right_confidences)) if right_confidences else 0,
                'low_confidence_frames': sum(1 for c in right_confidences 
                                             if c < self.config.MIN_HAND_CONFIDENCE)
            }
        }
        
        print(f"\n🎯 Confidence Analysis:")
        print(f"   Left hand mean: {analysis['left_hand']['mean_confidence']:.2f}")
        print(f"   Right hand mean: {analysis['right_hand']['mean_confidence']:.2f}")
        
        return analysis
    
    def _calculate_quality_score(self, tracking_metrics, physics_issues, confidence_analysis):
        """Calculate overall quality score (0-100)"""
        score = 100.0
        
        # Penalize low detection rates
        avg_detection = (tracking_metrics['left_hand_detection_rate'] +
                        tracking_metrics['right_hand_detection_rate']) / 2
        score -= (1 - avg_detection) * 30
        
        # Penalize physics issues
        total_physics_issues = (
            len(physics_issues['impossible_velocities']) +
            len(physics_issues['impossible_accelerations']) +
            len(physics_issues['teleportation_events'])
        )
        score -= min(total_physics_issues * 2, 30)
        
        # Penalize low confidence
        avg_confidence = (
            confidence_analysis['left_hand']['mean_confidence'] +
            confidence_analysis['right_hand']['mean_confidence']
        ) / 2
        score -= (1 - avg_confidence) * 20
        
        return max(0, score)
    
    def _generate_recommendations(self, score, tracking_metrics, physics_issues, confidence_analysis):
        """Generate actionable recommendations"""
        recommendations = []
        
        if tracking_metrics['left_hand_detection_rate'] < 0.5:
            recommendations.append("Left hand detection is poor. Ensure better visibility and lighting.")
        
        if tracking_metrics['right_hand_detection_rate'] < 0.5:
            recommendations.append("Right hand detection is poor. Ensure better visibility and lighting.")
        
        if len(physics_issues['teleportation_events']) > 10:
            recommendations.append("Many tracking jumps detected. Reduce occlusions or slow down movements.")
        
        avg_conf = (
            confidence_analysis['left_hand']['mean_confidence'] +
            confidence_analysis['right_hand']['mean_confidence']
        ) / 2
        
        if avg_conf < 0.7:
            recommendations.append("Low tracking confidence. Improve lighting and reduce motion blur.")
        
        if score < 60:
            recommendations.append("Overall quality is low. Consider re-recording.")
        
        if not recommendations:
            recommendations.append("Quality is good! Ready for use.")
        
        return recommendations