
'''
Convert raw metrics into:

ML-ready features

because raw data alone is usually not enough for good predictions.

Example

Raw data:

Time	CPU
10:00	40
10:05	50

ML model cannot understand trends well directly.

So this script creates:

CPU	   CPU_5min_ago	   CPU_avg_1hr	  CPU_change
50	    40	              45	        +10

This full pipeline is often called "feature engineering" or "featurization" — transforming raw data into features that are more informative for ML models.
step 1- Add time-based features (hour of day, day of week, etc.)
step 2- Add lagged features (previous time steps)
step 3- Add rolling window features (moving averages, std devs, etc.)
step 4- Add difference features (rate of change)
step 5- Define prediction targets (e.g., CPU usage 15 minutes in the future)
step 6- Handle missing values (drop or impute)
step 7- Save the final feature set for modeling
'''


"""
Stage 3: Transform raw CSVs into ML-ready features.
Outputs data/processed/features.parquet — DVC-tracked.
"""
import logging
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

with open("params.yaml") as f:
    params = yaml.safe_load(f)

LAG_WINDOWS     = params["features"]["lag_windows"]
ROLLING_WINDOWS = params["features"]["rolling_windows"]
HORIZON_AKS     = params["features"]["target_horizon_aks"]
HORIZON_QUEUE   = params["features"]["target_horizon_queue"]

def load_wide(path, value_col="avg"):
    """Load long-format CSV and pivot to wide format (one column per metric)."""
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.pivot_table(
        index="timestamp", columns="metric", values=value_col, aggfunc="mean"
    ).reset_index()
    df.columns.name = None
    return df.sort_values("timestamp").reset_index(drop=True)

def add_time_features(df):
    df["hour"]       = df["timestamp"].dt.hour
    df["minute"]     = df["timestamp"].dt.minute
    df["dayofweek"]  = df["timestamp"].dt.dayofweek
    df["dayofmonth"] = df["timestamp"].dt.day
    df["month"]      = df["timestamp"].dt.month
    df["is_weekend"] = (df["dayofweek"] >= 5).astype(int)
    df["is_business_hours"] = (
        (df["hour"] >= 9) & (df["hour"] < 18) & (~df["is_weekend"].astype(bool))
    ).astype(int)
    # Cyclic encoding — hour 23 and hour 0 should be "close" to each other
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["dow_sin"]  = np.sin(2 * np.pi * df["dayofweek"] / 7)
    df["dow_cos"]  = np.cos(2 * np.pi * df["dayofweek"] / 7)
    return df

def add_lag_features(df, numeric_cols):
    for col in numeric_cols:
        for lag in LAG_WINDOWS:
            df[f"{col}__lag{lag}"] = df[col].shift(lag)
    return df

def add_rolling_features(df, numeric_cols):
    for col in numeric_cols:
        for window in ROLLING_WINDOWS:
            df[f"{col}__roll{window}_mean"] = df[col].rolling(window, min_periods=1).mean()
            df[f"{col}__roll{window}_std"]  = df[col].rolling(window, min_periods=1).std().fillna(0)
            df[f"{col}__roll{window}_max"]  = df[col].rolling(window, min_periods=1).max()
    return df

def add_diff_features(df, numeric_cols):
    """Rate of change features — how fast is the metric moving?"""
    for col in numeric_cols:
        df[f"{col}__diff1"]  = df[col].diff(1)
        df[f"{col}__diff12"] = df[col].diff(12)   # 1-hour rate of change
    return df

def main():
    raw_dir = Path("data/raw")
    out_dir = Path("data/processed")
    out_dir.mkdir(parents=True, exist_ok=True)

    aks = load_wide(raw_dir / "aks_metrics.csv")
    sb  = load_wide(raw_dir / "servicebus_metrics.csv")

    log.info(f"AKS shape: {aks.shape}")
    log.info(f"Service Bus shape: {sb.shape}")

    # Merge on timestamp — AKS is the "left" spine, SB is joined to nearest 5-min interval
    df = pd.merge_asof(
        aks.sort_values("timestamp"),
        sb.sort_values("timestamp"),
        on="timestamp",
        tolerance=pd.Timedelta("5min"),
        direction="nearest",
        suffixes=("_aks", "_sb"),
    )
    df = df.sort_values("timestamp").reset_index(drop=True)
    log.info(f"Merged shape: {df.shape}")

    df = add_time_features(df)

    # Only add lag/rolling/diff to numeric metric columns (not time features)
    exclude = {"timestamp","hour","minute","dayofweek","dayofmonth",
               "month","is_weekend","is_business_hours",
               "hour_sin","hour_cos","dow_sin","dow_cos"}
    numeric_cols = [c for c in df.columns if c not in exclude and df[c].dtype != object]

    df = add_lag_features(df, numeric_cols)
    df = add_rolling_features(df, numeric_cols)
    df = add_diff_features(df, numeric_cols)

    # ── Define prediction targets ──────────────────────────────────────────────
    cpu_col   = "node_cpu_usage_percentage"
    queue_col = "ActiveMessages"

    if cpu_col in df.columns:
        df["target_cpu_15m"] = df[cpu_col].shift(-HORIZON_AKS)

    if queue_col in df.columns:
        df["target_queue_depth_30m"] = df[queue_col].shift(-HORIZON_QUEUE)

    # Drop rows with NaN targets or leading NaN from lags
    original_len = len(df)
    df = df.dropna(subset=[c for c in ["target_cpu_15m","target_queue_depth_30m"] if c in df.columns])
    df = df.reset_index(drop=True)
    log.info(f"After dropna: {len(df)} rows (dropped {original_len - len(df)})")

    out_path = out_dir / "features.parquet"
    df.to_parquet(out_path, index=False, engine="pyarrow")
    log.info(f"Features saved: {df.shape} → {out_path}")
    log.info(f"Target columns: {[c for c in df.columns if c.startswith('target_')]}")

if __name__ == "__main__":
    main()
