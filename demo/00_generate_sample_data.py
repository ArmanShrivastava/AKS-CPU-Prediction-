"""
Demo: Generate sample telemetry data for the MLOps pipeline.

This script creates synthetic metrics that simulate:
- AKS pod CPU saturation
- Service Bus queue depth
- VM memory usage
- Request error rates

Output:
  data/raw/demo_metrics.csv - telemetry for the past 30 days
"""

import csv
import logging
from datetime import datetime, timedelta
import random
import math
import pandas as pd
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

# Configuration
LOOKBACK_DAYS = 30
INTERVAL_MINUTES = 5
OUTPUT_DIR = Path("data/raw")
OUTPUT_FILE = OUTPUT_DIR / "demo_metrics.csv"

def generate_synthetic_metrics():
    """
    Generate synthetic metrics with realistic patterns:
    - CPU: peaks during business hours (9 AM - 5 PM)
    - Queue depth: increases throughout day, resets overnight
    - Memory: gradual increase, some variance
    - Error rate: spikes occasionally
    """
    log.info(f"Generating {LOOKBACK_DAYS} days of synthetic telemetry...")
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    records = []
    now = datetime.now()
    start = now - timedelta(days=LOOKBACK_DAYS)
    
    current = start
    while current <= now:
        hour = current.hour
        day_of_week = current.weekday()
        
        # CPU: peaks 9 AM - 5 PM (business hours)
        if 9 <= hour <= 17:
            cpu_base = 70 + random.gauss(10, 5)
        else:
            cpu_base = 30 + random.gauss(5, 3)
        cpu = max(5, min(99, cpu_base))
        
        # Queue depth: builds up during day, lower at night
        queue_base = (hour / 24) * 1000 if hour > 6 else 100
        queue_depth = max(0, queue_base + random.gauss(0, 50))
        
        # Memory: gradual increase, reset periodically
        memory_base = 60 + (current.hour / 24) * 20
        memory = max(10, min(95, memory_base + random.gauss(0, 5)))
        
        # Error rate: mostly low, occasional spikes
        if random.random() < 0.02:  # 2% chance of spike
            error_rate = random.uniform(5, 15)
        else:
            error_rate = random.uniform(0.1, 1.0)
        
        # Request rate: higher during business hours
        if 8 <= hour <= 18:
            req_rate = random.gauss(500, 100)
        else:
            req_rate = random.gauss(100, 30)
        req_rate = max(0, req_rate)
        
        records.append({
            'timestamp': current.isoformat(),
            'aks_cpu_percent': round(cpu, 2),
            'servicebus_queue_depth': round(queue_depth, 0),
            'vm_memory_percent': round(memory, 2),
            'error_rate_percent': round(error_rate, 3),
            'request_count_per_min': round(req_rate, 0),
        })
        
        current += timedelta(minutes=INTERVAL_MINUTES)
    
    # Write to CSV
    df = pd.DataFrame(records)
    df.to_csv(OUTPUT_FILE, index=False)
    log.info(f"✓ Generated {len(records)} records -> {OUTPUT_FILE}")
    log.info(f"  Date range: {records[0]['timestamp']} to {records[-1]['timestamp']}")
    log.info(f"  Columns: {', '.join(df.columns)}")
    
    return OUTPUT_FILE

if __name__ == "__main__":
    generate_synthetic_metrics()
    log.info("Sample data generation complete!")
