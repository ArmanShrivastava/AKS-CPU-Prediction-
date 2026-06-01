"""
Demo: Feature engineering - create lag and rolling window features for forecasting.

Input:  data/raw/demo_metrics.csv (raw telemetry)
Output: data/processed/demo_features.csv (engineered features)

Feature engineering strategy:
- Lag features: capture temporal patterns (what happened N intervals ago?)
- Rolling window stats: capture trends (mean/max/min over past N intervals)
- Targets: create prediction targets (what will happen N intervals ahead?)

These features help the model learn temporal dynamics.
"""

import logging
import pandas as pd
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

INPUT_FILE = Path("data/raw/demo_metrics.csv")
OUTPUT_DIR = Path("data/processed")
OUTPUT_FILE = OUTPUT_DIR / "demo_features.csv"

# Feature configuration (from params.yaml)
LAG_WINDOWS = [1, 3, 6, 12, 24, 48]  # 5min, 15min, 30min, 1hr, 2hr, 4hr
ROLLING_WINDOWS = [12, 36, 144]       # 1hr, 3hr, 12hr
FORECAST_HORIZON = 3                  # predict 15 minutes ahead

def create_features():
    """Create lag and rolling window features."""
    log.info("Creating features from raw telemetry...")
    
    # Load raw data
    df = pd.read_csv(INPUT_FILE)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    log.info(f"Loaded {len(df)} raw records")
    
    # === CREATE LAG FEATURES ===
    # For each metric, create lag_1, lag_3, lag_6, etc.
    metrics = ['aks_cpu_percent', 'servicebus_queue_depth', 'vm_memory_percent', 
               'error_rate_percent', 'request_count_per_min']
    
    for metric in metrics:
        for lag in LAG_WINDOWS:
            df[f'{metric}_lag{lag}'] = df[metric].shift(lag)
    
    log.info(f"✓ Created {len(metrics) * len(LAG_WINDOWS)} lag features")
    
    # === CREATE ROLLING WINDOW FEATURES ===
    # For each metric and window, create mean, max, min, std
    for metric in metrics:
        for window in ROLLING_WINDOWS:
            df[f'{metric}_roll{window}_mean'] = df[metric].rolling(window=window).mean()
            df[f'{metric}_roll{window}_max'] = df[metric].rolling(window=window).max()
            df[f'{metric}_roll{window}_min'] = df[metric].rolling(window=window).min()
            df[f'{metric}_roll{window}_std'] = df[metric].rolling(window=window).std()
    
    log.info(f"✓ Created {len(metrics) * len(ROLLING_WINDOWS) * 4} rolling window features")
    
    # === CREATE TARGETS ===
    # Shift the target N intervals into the future
    df['target_aks_cpu_ahead'] = df['aks_cpu_percent'].shift(-FORECAST_HORIZON)
    df['target_queue_depth_ahead'] = df['servicebus_queue_depth'].shift(-FORECAST_HORIZON)
    
    log.info(f"✓ Created forecast targets (horizon={FORECAST_HORIZON} intervals)")
    
    # === REMOVE ROWS WITH NaNs ===
    # NaNs appear due to lag/rolling window operations and future targets
    initial_len = len(df)
    df = df.dropna()
    dropped = initial_len - len(df)
    
    log.info(f"✓ Removed {dropped} rows with NaN values (new shape: {len(df)} rows)")
    
    # === SAVE ===
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)
    
    log.info(f"✓ Saved {len(df)} feature records -> {OUTPUT_FILE}")
    log.info(f"  Total features: {len(df.columns)}")
    log.info(f"  Sample columns: {', '.join(df.columns[:10])}")
    
    return OUTPUT_FILE

if __name__ == "__main__":
    create_features()
    log.info("Feature engineering complete!")
