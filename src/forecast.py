"""Next-day forecasts of observed energy used at low occupancy, in kWh.

The exported flag fixes the published definition of low occupancy. This
backtest assumes that definition is known. Each forecast can use observed
waste through the previous local day, including earlier days in the test set.
There is no scaling up of partial-day energy or filling across meter outages.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import make_scorer, mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import config as C, features as F, models as M


MIN_INTERVALS = 100
RIDGE_ALPHAS = (0.1, 1.0, 10.0, 100.0)
BASELINES = {"Persistence": "waste_lag_1d", "Seasonal naive": "waste_lag_7d"}
SCORE_COLUMNS = ["building", "model", "mae_kwh", "rmse_kwh", "r2", "skill",
                 "n_test", "validation_mae_kwh", "selected"]
PREDICTION_COLUMNS = ["building", "date", "actual_kwh", "predicted_kwh", "model"]
IMPORTANCE_COLUMNS = ["building", "model", "feature", "measure", "value"]


@dataclass
class ForecastResult:
    """In-memory tables for one building. Scores include both baselines."""

    coverage: dict
    scores: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=SCORE_COLUMNS))
    predictions: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=PREDICTION_COLUMNS))
    importance: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=IMPORTANCE_COLUMNS))
    selected_model: str | None = None
    ridge_alpha: float | None = None
    forecast_date: pd.Timestamp | None = None
    forecast_kwh: float | None = None
    forecast_status: str = "Insufficient eligible days for chronological evaluation"


def daily_targets(intervals: pd.DataFrame) -> pd.DataFrame:
    """One row per local date; an insufficiently observed day has a NaN target."""
    if intervals.empty:
        return pd.DataFrame(columns=["usable_intervals", "low_intervals", "actual_kwh"],
                            index=pd.DatetimeIndex([], tz=C.TIMEZONE, name="date"))
    work = intervals[["power_w", "low_occupancy"]].tz_convert(C.TIMEZONE).sort_index()
    if not work.index.is_unique or not work.index.equals(work.index.floor(C.TARGET_FREQ)):
        raise ValueError("Expected one reading per ten-minute grid timestamp.")
    valid = np.isfinite(work["power_w"]) & work["low_occupancy"].notna()
    low = valid & work["low_occupancy"].fillna(False)
    energy = F.add_energy_column(work)["kwh"].where(low, 0.0)
    daily = pd.DataFrame({
        "usable_intervals": valid.resample("D").sum(),
        "low_intervals": low.resample("D").sum(),
        "actual_kwh": energy.resample("D").sum(),
    }).rename_axis("date")
    daily.loc[daily["usable_intervals"] < MIN_INTERVALS, "actual_kwh"] = np.nan
    return daily


def forecast_features(target: pd.Series) -> pd.DataFrame:
    """Target-date features, including a row for the day after the last record."""
    dates = target.index
    if not target.empty:
        dates = pd.date_range(target.index.min(), target.index.max() + pd.DateOffset(days=1),
                              freq="D", name="date")
    daily = target.reindex(dates)
    past = daily.shift(1)
    weekday_angle = 2 * np.pi * dates.dayofweek / 7
    month_angle = 2 * np.pi * (dates.month - 1) / 12
    calendar = F.add_calendar_features(pd.DataFrame(index=dates))
    return pd.DataFrame({
        "waste_lag_1d": past,
        "waste_lag_7d": daily.shift(7),
        "waste_roll_7d_mean": past.rolling(7, min_periods=4).mean(),
        "waste_roll_28d_mean": past.rolling(28, min_periods=14).mean(),
        "weekday_sin": np.sin(weekday_angle), "weekday_cos": np.cos(weekday_angle),
        "month_sin": np.sin(month_angle), "month_cos": np.cos(month_angle),
        "is_vacation": calendar["is_vacation"].astype(int),
    }, index=dates)


def _clipped_mae(y, prediction):
    return mean_absolute_error(y, np.maximum(prediction, 0))


def _predict(name, fitted, features):
    if name in BASELINES:
        return features[BASELINES[name]].to_numpy()
    return np.maximum(fitted[name].predict(features), 0.0)


def run_building(building: str, intervals: pd.DataFrame) -> ForecastResult:
    """Fit on training days, select by validation MAE, score on common test dates.

    All candidates use the same eligible dates in the backtest. For the next
    day, a selected baseline only requires its own lag. The selected estimator
    is the one evaluated on test; no parameters are refitted on test outcomes.
    """
    daily = daily_targets(intervals)
    covered = daily["actual_kwh"].notna()
    result = ForecastResult(coverage={
        "building": building, "days_available": len(daily), "days_covered": int(covered.sum()),
        "days_dropped_coverage": int((~covered).sum()),
        "days_with_low_occupancy": int((covered & daily["low_intervals"].gt(0)).sum()),
        "days_dropped_history": 0, "days_eligible": 0,
        "n_train": 0, "n_validation": 0, "n_test": 0,
    })
    if daily.empty:
        result.forecast_status = "No interval readings"
        return result
    result.forecast_date = daily.index[-1] + pd.DateOffset(days=1)
    if not covered.any():
        result.forecast_status = "No day meets the interval coverage requirement"
        return result
    features = forecast_features(daily["actual_kwh"])
    eligible = features.join(daily["actual_kwh"]).dropna()
    result.coverage.update(days_eligible=len(eligible),
                           days_dropped_history=int(covered.sum()) - len(eligible))
    # At least four training days for three expanding folds and two test
    # observations for R². Eight eligible days satisfy the project's split.
    if len(eligible) < 8:
        return result
    train, val, test = M.chronological_split(eligible)
    result.coverage.update(n_train=len(train), n_validation=len(val), n_test=len(test))
    columns = features.columns
    ridge = GridSearchCV(
        make_pipeline(StandardScaler(), Ridge()), {"ridge__alpha": RIDGE_ALPHAS},
        cv=TimeSeriesSplit(n_splits=3), scoring=make_scorer(_clipped_mae, greater_is_better=False),
        error_score="raise",
    ).fit(train[columns], train["actual_kwh"])
    forest = RandomForestRegressor(n_estimators=100, min_samples_leaf=5, random_state=C.SEED)
    forest.fit(train[columns], train["actual_kwh"])
    fitted = {"Ridge": ridge.best_estimator_, "Random forest": forest}
    result.ridge_alpha = ridge.best_params_["ridge__alpha"]
    names = [*BASELINES, *fitted]  # exact validation ties favour the simpler baseline
    validation_mae = {
        name: mean_absolute_error(val["actual_kwh"], _predict(name, fitted, val[columns]))
        for name in names
    }
    winner = min(names, key=validation_mae.get)
    result.selected_model = winner

    actual = test["actual_kwh"]
    seasonal_mae = mean_absolute_error(actual, test[BASELINES["Seasonal naive"]])
    scores, predictions = [], []
    for name in names:
        predicted = _predict(name, fitted, test[columns])
        mae = mean_absolute_error(actual, predicted)
        scores.append({
            "building": building, "model": name, "mae_kwh": mae,
            "rmse_kwh": np.sqrt(mean_squared_error(actual, predicted)),
            "r2": r2_score(actual, predicted) if actual.nunique() > 1 else np.nan,
            "skill": 1 - mae / seasonal_mae if seasonal_mae > 0 else np.nan,
            "n_test": len(test), "validation_mae_kwh": validation_mae[name], "selected": name == winner,
        })
        predictions.append(pd.DataFrame({
            "building": building, "date": actual.index, "actual_kwh": actual.to_numpy(),
            "predicted_kwh": predicted, "model": name,
        }))
    result.scores = pd.DataFrame(scores, columns=SCORE_COLUMNS)
    result.predictions = pd.concat(predictions, ignore_index=True)
    result.importance = pd.concat([
        pd.DataFrame({"building": building, "model": name, "feature": columns,
                      "measure": measure, "value": weights})
        for name, measure, weights in (
            ("Ridge", "coefficient_kwh_per_training_sd", fitted["Ridge"]["ridge"].coef_),
            ("Random forest", "impurity_importance", forest.feature_importances_),
        )
    ], ignore_index=True)
    tomorrow = features.tail(1)
    needed = [BASELINES[winner]] if winner in BASELINES else columns
    missing = tomorrow[needed].isna().iloc[0]
    if missing.any():
        result.forecast_status = "Missing forecast history: " + ", ".join(missing.index[missing])
    else:
        result.forecast_kwh = float(_predict(winner, fitted, tomorrow)[0])
        result.forecast_status = "Available"
    return result
