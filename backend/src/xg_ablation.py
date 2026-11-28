import os.path

import pandas as pd
from scipy.stats import wilcoxon

from features import FEATURES, XG_FEATURES, add_training_features
from path import PROCESSED_DATA_DIR
from replay import DATASET_PATH, FplXP, Rolling3, StaticLGBM, gw_errors, replay_season
from seasons import XG_TEST, XG_TUNING

# LightGBM on core features vs core + xG, both walk-forward replayed and trained
# on exactly the same rows: xG-era seasons only (2022/23 on), and only rows where every xG feature exists
# (vaastav has no xG for 2022/23 GW1-15). So the only difference between the two models is the features.
# The decision is made on XG_TUNING; XG_TEST is only reported. 2022/23 is the first xG season, so a
# static model has nothing to train on yet: it is training history only, and 2023/24 is the tuning season.
#   python src/xg_ablation.py

ERRORS_PATH = os.path.join(PROCESSED_DATA_DIR, "xg_ablation_gw_errors.csv")
CORE, WITH_XG = "lgbm_core", "lgbm_core_xg"


def xg_role(season):
    return "tuning" if season in XG_TUNING else "test"


if __name__ == "__main__":
    df = add_training_features(pd.read_csv(DATASET_PATH, low_memory=False))
    df = df[df["season"] >= XG_TUNING[0]]
    print(f"Dropped {df[XG_FEATURES].isna().any(axis=1).sum()} xG-era rows without xG features")
    df = df.dropna(subset=XG_FEATURES)

    models = [Rolling3(), FplXP(), StaticLGBM(FEATURES, name=CORE), StaticLGBM(FEATURES + XG_FEATURES, name=WITH_XG)]
    names = [m.name for m in models]
    preds = pd.concat([replay_season(df, s, models) for s in XG_TUNING + XG_TEST], ignore_index=True)
    preds = preds.dropna(subset=[CORE, WITH_XG])  # 2022/23: no earlier xG season to train on
    errors = gw_errors(preds, names)
    errors["role"] = errors["season"].map(xg_role)
    errors.to_csv(ERRORS_PATH, index=False)
    print(f"Saved {ERRORS_PATH}")

    preds["role"] = preds["season"].map(xg_role)
    preds["played"] = preds["minutes"] > 0
    abs_err = {m: (preds["total_points"] - preds[m]).abs() for m in names}
    mae = pd.DataFrame(abs_err).join(preds[["role", "season", "played"]])
    print("\nMAE per season (same rows for every model; fpl_xp only where recorded)")
    print(mae.groupby(["role", "season"])[names].mean().round(3).to_string())
    print("\nMAE by whether the player played")
    print(mae.groupby(["role", "played"])[[CORE, WITH_XG]].mean().round(3).to_string())

    # paired test on per-GW MAE: does core + xG beat core in the same gameweeks?
    print("\nPer-GW MAE difference (core - core+xG; > 0 means xG helps), Wilcoxon signed-rank")
    wide = errors[errors["model"].isin([CORE, WITH_XG])].pivot_table(
        index=["role", "season", "gameweek"], columns="model", values="mae")
    for r, g in wide.groupby("role"):
        diff = g[CORE] - g[WITH_XG]
        p = wilcoxon(diff).pvalue
        print(f"{r:7s} GWs={len(diff):3d}  mean diff={diff.mean():+.4f}  xG better in {(diff > 0).mean():.0%} of GWs  p={p:.3g}")
