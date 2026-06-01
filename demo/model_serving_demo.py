"""
Model Serving: Inference endpoint for predictions

This script demonstrates how the deployed model handles inference requests.

In production, this would run inside a KServe predictor pod and:
1. Load model from blob storage
2. Accept HTTP requests (REST or gRPC)
3. Perform inference
4. Return predictions with metadata

Key concepts:
- Model versioning: Load from MLflow registry
- Caching: Keep model in memory after first load
- Monitoring: Track latency, throughput, errors
- Error handling: Graceful degradation on failure
"""

import json
import logging
import time
from typing import Dict, List, Any
from datetime import datetime
import numpy as np
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

MODEL_PATH = Path("training/models/demo_aks_cpu_forecast.pkl")
FEATURE_COLS = [
    'aks_cpu_percent', 'aks_cpu_percent_lag1', 'aks_cpu_percent_lag3',
    'servicebus_queue_depth', 'servicebus_queue_depth_lag1',
    'vm_memory_percent', 'vm_memory_percent_lag1',
    'error_rate_percent', 'request_count_per_min',
    # ... plus all other engineered features
]

# ─────────────────────────────────────────────────────────────────────────────
# Model predictor
# ─────────────────────────────────────────────────────────────────────────────

class ModelPredictor:
    """Wraps loaded model and handles predictions."""
    
    def __init__(self, model_path: Path):
        """Load model from disk."""
        self.model_path = model_path
        self.model = None
        self.loaded_at = None
        self.prediction_count = 0
        self.total_latency = 0.0
        
    def load(self):
        """Load model from file."""
        if self.model is not None:
            log.info("Model already loaded, using cached version")
            return
        
        log.info(f"Loading model from {self.model_path}...")
        
        try:
            import lightgbm as lgb
            self.model = lgb.Booster(model_file=str(self.model_path))
            self.loaded_at = datetime.now().isoformat()
            log.info(f"✓ Model loaded successfully ({self.model.num_trees()} trees)")
        except Exception as e:
            log.error(f"Failed to load model: {e}")
            raise
    
    def predict(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Make prediction on input features.
        
        Args:
            features: Dict mapping feature names to values
        
        Returns:
            Dict with prediction, confidence, latency, etc.
        """
        if self.model is None:
            raise ValueError("Model not loaded. Call load() first.")
        
        start_time = time.time()
        
        # Convert dict to feature vector
        feature_vector = np.array([features.get(col, 0.0) for col in FEATURE_COLS]).reshape(1, -1)
        
        # Predict
        prediction = self.model.predict(feature_vector)[0]
        
        # Compute latency
        latency_ms = (time.time() - start_time) * 1000
        self.total_latency += latency_ms
        self.prediction_count += 1
        
        # Confidence: based on input data availability
        n_features = len([v for v in features.values() if v is not None])
        confidence = min(0.99, n_features / len(FEATURE_COLS))
        
        return {
            'prediction': float(prediction),
            'target': 'aks_cpu_percent_15min_ahead',
            'unit': '%',
            'confidence': float(confidence),
            'latency_ms': round(latency_ms, 2),
            'timestamp': datetime.now().isoformat(),
            'model_loaded_at': self.loaded_at,
        }
    
    def health_check(self) -> Dict[str, Any]:
        """Return health status."""
        return {
            'status': 'ready' if self.model is not None else 'not_ready',
            'model_loaded': self.model is not None,
            'loaded_at': self.loaded_at,
            'predictions_served': self.prediction_count,
            'avg_latency_ms': round(self.total_latency / max(1, self.prediction_count), 2),
        }

# ─────────────────────────────────────────────────────────────────────────────
# Inference scenarios
# ─────────────────────────────────────────────────────────────────────────────

def scenario_normal_load():
    """Scenario 1: Normal business hours - moderate CPU."""
    return {
        'aks_cpu_percent': 45.2,
        'aks_cpu_percent_lag1': 44.8,
        'aks_cpu_percent_lag3': 43.5,
        'servicebus_queue_depth': 342,
        'servicebus_queue_depth_lag1': 338,
        'vm_memory_percent': 62.1,
        'vm_memory_percent_lag1': 61.8,
        'error_rate_percent': 0.5,
        'request_count_per_min': 245,
    }


def scenario_peak_load():
    """Scenario 2: Peak load - high CPU, queue building up."""
    return {
        'aks_cpu_percent': 78.5,
        'aks_cpu_percent_lag1': 75.2,
        'aks_cpu_percent_lag3': 70.1,
        'servicebus_queue_depth': 892,
        'servicebus_queue_depth_lag1': 845,
        'vm_memory_percent': 85.3,
        'vm_memory_percent_lag1': 82.1,
        'error_rate_percent': 2.1,
        'request_count_per_min': 1250,
    }


def scenario_anomaly():
    """Scenario 3: Anomaly - sudden spike."""
    return {
        'aks_cpu_percent': 95.2,
        'aks_cpu_percent_lag1': 48.1,
        'aks_cpu_percent_lag3': 45.2,
        'servicebus_queue_depth': 5234,
        'servicebus_queue_depth_lag1': 350,
        'vm_memory_percent': 91.8,
        'vm_memory_percent_lag1': 62.3,
        'error_rate_percent': 8.7,
        'request_count_per_min': 4250,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Demo server
# ─────────────────────────────────────────────────────────────────────────────

class DemoServer:
    """Simulates KServe inference endpoint."""
    
    def __init__(self):
        self.predictor = ModelPredictor(MODEL_PATH)
        self.predictor.load()
    
    def predict_endpoint(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle prediction request."""
        try:
            result = self.predictor.predict(request)
            result['status'] = 'success'
            return result
        except Exception as e:
            log.error(f"Prediction failed: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat(),
            }
    
    def ready_endpoint(self) -> Dict[str, Any]:
        """Health check endpoint."""
        return self.predictor.health_check()
    
    def run_demo(self):
        """Run inference demonstrations."""
        
        log.info("="*70)
        log.info("MODEL SERVING DEMONSTRATION")
        log.info("="*70)
        
        # === Scenario 1: Normal Load ===
        log.info("\n[SCENARIO 1] Normal Business Hours")
        log.info("-" * 70)
        
        req1 = scenario_normal_load()
        log.info("Input features:")
        for key, val in list(req1.items())[:5]:
            log.info(f"  {key}: {val}")
        
        resp1 = self.predict_endpoint(req1)
        log.info(f"\nPrediction:")
        log.info(f"  CPU (15 min ahead): {resp1['prediction']:.2f}%")
        log.info(f"  Confidence: {resp1['confidence']:.1%}")
        log.info(f"  Latency: {resp1['latency_ms']:.2f}ms")
        
        # === Scenario 2: Peak Load ===
        time.sleep(0.5)  # Small delay between requests
        
        log.info("\n[SCENARIO 2] Peak Load Period")
        log.info("-" * 70)
        
        req2 = scenario_peak_load()
        log.info("Input features:")
        for key, val in list(req2.items())[:5]:
            log.info(f"  {key}: {val}")
        
        resp2 = self.predict_endpoint(req2)
        log.info(f"\nPrediction:")
        log.info(f"  CPU (15 min ahead): {resp2['prediction']:.2f}%")
        log.info(f"  Confidence: {resp2['confidence']:.1%}")
        log.info(f"  Latency: {resp2['latency_ms']:.2f}ms")
        
        # === Scenario 3: Anomaly ===
        time.sleep(0.5)
        
        log.info("\n[SCENARIO 3] Anomalous Spike")
        log.info("-" * 70)
        
        req3 = scenario_anomaly()
        log.info("Input features:")
        for key, val in list(req3.items())[:5]:
            log.info(f"  {key}: {val}")
        
        resp3 = self.predict_endpoint(req3)
        log.info(f"\nPrediction:")
        log.info(f"  CPU (15 min ahead): {resp3['prediction']:.2f}%")
        log.info(f"  Confidence: {resp3['confidence']:.1%}")
        log.info(f"  Latency: {resp3['latency_ms']:.2f}ms")
        
        # === Health Check ===
        log.info("\n[ENDPOINT] Health Check")
        log.info("-" * 70)
        
        health = self.ready_endpoint()
        log.info(f"Status: {health['status'].upper()}")
        log.info(f"Predictions served: {health['predictions_served']}")
        log.info(f"Average latency: {health['avg_latency_ms']:.2f}ms")
        log.info(f"Model loaded at: {health['loaded_at']}")
        
        # === Deployment Info ===
        log.info("\n[DEPLOYMENT] Configuration")
        log.info("-" * 70)
        log.info("Endpoint: http://demo-cpu-forecast.serving.svc.cluster.local:8080")
        log.info("Model: LightGBM (CPU forecast)")
        log.info("Protocol: gRPC + REST (KServe V2)")
        log.info("Replicas: 2-10 (auto-scaled by KEDA)")
        log.info("Canary traffic: 10% (new) / 90% (stable)")
        
        log.info("\n" + "="*70)
        log.info("✓ SERVING DEMONSTRATION COMPLETE")
        log.info("="*70 + "\n")


if __name__ == "__main__":
    server = DemoServer()
    server.run_demo()
