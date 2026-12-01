import os.path

import joblib
import pandas as pd

from features import add_training_features
from path import MODELS_DIR
from replay import DATASET_PATH, StaticLGBM

# The served model is the replay's static_lgbm for the current season, built by the same code:
# trained once on every earlier season and not refit during the season. So the dashboard serves
# exactly the model the walk-forward replay evaluates (its current-season rows in replay_predictions.csv).
# Retraining during the season comes later from the chosen RQ2 strategy, as a recommendation.
# Features are built in memory exactly as replay.py builds them: reading them back from a CSV
# changes floats by ~1e-14, enough to move LightGBM's splits.

MODEL_PATH = os.path.join(MODELS_DIR, 'lgbm_model.pkl')


def train_served_model(df):
    # df: every season with training features; returns the fitted static_lgbm for the latest season
    season = df["season"].max()
    history = df[df["season"] < season]
    if history.empty:
        raise SystemExit("Need at least one earlier season to train on")
    model = StaticLGBM()
    model.start(history)
    return model, history


if __name__ == "__main__":
    df = add_training_features(pd.read_csv(DATASET_PATH, low_memory=False))
    model, history = train_served_model(df)
    joblib.dump(model.model, MODEL_PATH)
    print(f"Trained {model.name} for {df['season'].max()} on {len(history)} rows from "
          f"{history['season'].min()} to {history['season'].max()}; saved {MODEL_PATH}")
