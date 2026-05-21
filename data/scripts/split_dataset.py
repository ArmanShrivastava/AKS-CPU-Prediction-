"""
Stage 4: split_dataset.py

Creates chronological train/validation/test splits.

CRITICAL: Never shuffle time-series data.
Here is why:

If you shuffle and split 80/10/10:
- Training set contains rows from all time periods including the future
- Validation set contains rows from all time periods
- Model learns to "predict" values it has already seen in training
- Validation metrics look great: model achieves 2% MAPE
- In production: model has never seen the future, gets 25% MAPE
- This is called data leakage — future information leaked into training

Correct chronological split:
- Training: oldest 80% of time
- Validation: next 10% of time
- Test: newest 10% of time (completely held out, simulates production)
- Model has never seen any validation or test timestamps during training

Our split (configured in params.yaml):
- test_days=7: last 7 days = test set
- val_days=7: 7 days before test = validation set
- Everything before that = training set

Typical timeline (30 days total):
|------- train (16 days) ------|--- val (7 days) ---|--- test (7 days) ---|
                               ^                     ^                     ^
                         val_start             test_start             max_timestamp
"""

import logging
from pathlib import Path

import pandas as pd
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

with open("params.yaml") as f:
    config = yaml.safe_load(f)

split_config = config["split"]
VAL_DAYS  = split_config["val_days"]
TEST_DAYS = split_config["test_days"]

OUT_DIR = Path("data/processed")


def main():
    # Load the feature-engineered dataset
    df = pd.read_parquet(OUT_DIR / "features.parquet")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").reset_index(drop=True)

    log.info(f"Total rows: {len(df):,}")
    log.info(f"Time range: {df['timestamp'].min()} → {df['timestamp'].max()}")

    # Calculate split boundaries
    max_ts     = df["timestamp"].max()
    test_start = max_ts - pd.Timedelta(days=TEST_DAYS)
    val_start  = test_start - pd.Timedelta(days=VAL_DAYS)

    log.info(f"Split boundaries:")
    log.info(f"  Training:   up to {val_start.date()}")
    log.info(f"  Validation: {val_start.date()} → {test_start.date()}")
    log.info(f"  Test:       {test_start.date()} → {max_ts.date()}")

    # Create splits using boolean masks (no shuffling)
    train = df[df["timestamp"] < val_start].reset_index(drop=True)
    val   = df[(df["timestamp"] >= val_start) & (df["timestamp"] < test_start)].reset_index(drop=True)
    test  = df[df["timestamp"] >= test_start].reset_index(drop=True)

    # Sanity checks
    assert len(train) > 0, "Training set is empty!"
    assert len(val) > 0,   "Validation set is empty!"
    assert len(test) > 0,  "Test set is empty!"
    assert train["timestamp"].max() < val["timestamp"].min(), "Train/val overlap!"
    assert val["timestamp"].max() < test["timestamp"].min(),  "Val/test overlap!"

    # Log split sizes and percentages
    total = len(df)
    log.info(f"Train: {len(train):,} rows ({len(train)/total:.1%})")
    log.info(f"Val:   {len(val):,} rows ({len(val)/total:.1%})")
    log.info(f"Test:  {len(test):,} rows ({len(test)/total:.1%})")

    # Log target statistics per split — important sanity check
    # If test target mean is very different from train, the model may struggle
    for split_name, split_df in [("train", train), ("val", val), ("test", test)]:
        for tc in [c for c in split_df.columns if c.startswith("target_")]:
            log.info(
                f"{split_name}/{tc}: "
                f"mean={split_df[tc].mean():.2f} "
                f"std={split_df[tc].std():.2f}"
            )

    # Save splits
    train.to_parquet(OUT_DIR / "train.parquet", index=False, engine="pyarrow")
    val.to_parquet(OUT_DIR /   "val.parquet",   index=False, engine="pyarrow")
    test.to_parquet(OUT_DIR /  "test.parquet",  index=False, engine="pyarrow")

    log.info("Splits saved successfully.")


if __name__ == "__main__":
    main()