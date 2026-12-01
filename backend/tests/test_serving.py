import numpy as np

from features import FEATURES, add_training_features
from model import train_served_model
from replay import StaticLGBM, replay_season


def test_served_model_is_the_replayed_model(raw):
    # the dashboard must serve the model the replay evaluates: same training rows, same predictions
    df = add_training_features(raw)
    season = df["season"].max()
    served, history = train_served_model(df)
    assert set(history["season"]) == set(df["season"]) - {season}

    replayed = replay_season(df, season, [StaticLGBM()])
    rows = df[df["season"] == season].copy()
    rows["served"] = served.predict(rows)
    both = rows.merge(replayed, on=["player_id", "gameweek"])
    assert len(both) == len(rows)
    np.testing.assert_array_equal(both["served"], both["static_lgbm"])
