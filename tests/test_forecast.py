"""Hand-worked targets and chronological contracts for the next-day forecast."""

import numpy as np
import pandas as pd
import pytest

from conftest import ten_minute_index
from src import features, forecast


@pytest.fixture(autouse=True)
def synthetic_calendar(monkeypatch):
    days = pd.date_range("2015-06-01", periods=180, freq="D")
    calendar = pd.DataFrame({"activity": np.where(days.dayofweek < 5, "H", "L"),
                             "working_day": (days.dayofweek < 5).astype(int)}, index=days.date)
    monkeypatch.setattr(features, "load_official_calendar", lambda: calendar)


def readings(power, low):
    return pd.DataFrame({"power_w": np.asarray(power, dtype=float),
                         "low_occupancy": np.asarray(low, dtype=bool)},
                        index=ten_minute_index(len(power)))


def numbered_days(n):
    # One qualifying interval each day: 6,000 W x 1/6 h = 1 kWh per day number.
    power = np.repeat(6000.0 * np.arange(1, n + 1), 144)
    return readings(power, np.tile(np.arange(144) == 0, n))


def test_hand_worked_day_zero_day_and_local_midnight():
    frame = readings(np.full(288, 3000), np.arange(288) < 6)
    daily = forecast.daily_targets(frame.tz_convert("UTC"))
    assert daily.index.tz == frame.index.tz
    assert daily["usable_intervals"].tolist() == [144, 144]
    assert daily["low_intervals"].tolist() == [6, 0]
    assert daily["actual_kwh"].tolist() == [3.0, 0.0]


def test_outage_is_counted_and_partial_days_are_not_scaled_up():
    frame = readings(np.full(432, 6000), np.full(432, True))
    frame = frame.iloc[np.r_[0:100, 288:388]].copy()
    frame.iloc[-1, frame.columns.get_loc("power_w")] = np.nan
    daily = forecast.daily_targets(frame)
    assert daily["usable_intervals"].tolist() == [100, 0, 99]
    assert daily["actual_kwh"].iloc[0] == pytest.approx(100)
    assert daily["actual_kwh"].iloc[1:].isna().all()
    result = forecast.run_building("Example", frame)
    assert result.coverage["days_dropped_coverage"] == 2
    assert result.coverage["days_dropped_history"] == 1
    assert result.scores.empty


@pytest.mark.parametrize("empty", [True, False], ids=["no-intervals", "all-days-unusable"])
def test_absent_target_returns_empty_output_tables(empty):
    frame = numbered_days(1).iloc[:0 if empty else 50]
    result = forecast.run_building("Example", frame)
    assert result.scores.empty and result.predictions.empty and result.importance.empty
    assert result.forecast_kwh is None
    assert result.coverage["days_eligible"] == 0


def test_features_cannot_see_target_day_or_any_later_reading():
    frame = numbered_days(40)
    cutoff = frame.index[30 * 144]
    changed = frame.copy()
    changed.loc[cutoff:, "power_w"] *= 100
    before, after = [forecast.forecast_features(forecast.daily_targets(f)["actual_kwh"])
                     for f in (frame, changed)]
    pd.testing.assert_frame_equal(before.loc[:cutoff], after.loc[:cutoff])
    row = before.loc[cutoff]
    assert row["waste_lag_1d"] == 30
    assert row["waste_lag_7d"] == 24
    assert row["waste_roll_7d_mean"] == pytest.approx(27)
    assert row["waste_roll_28d_mean"] == pytest.approx(16.5)
    assert after.iloc[31]["waste_lag_1d"] == pytest.approx(3100)


def test_missing_dates_are_not_shifted_or_filled():
    target = forecast.daily_targets(numbered_days(32))["actual_kwh"]
    # Remove a date entirely. It must still occupy its slot on the calendar.
    x = forecast.forecast_features(target.drop(target.index[20]))
    assert np.isnan(x.iloc[21]["waste_lag_1d"])
    assert np.isnan(x.iloc[27]["waste_lag_7d"])
    assert x.iloc[21]["waste_roll_7d_mean"] == pytest.approx((15 + 20) / 2)
    assert x.iloc[13].isna()["waste_roll_28d_mean"]
    assert x.iloc[14]["waste_roll_28d_mean"] == pytest.approx(7.5)
    sparse = forecast.forecast_features(target.drop(target.index[17:21]))
    assert np.isnan(sparse.iloc[21]["waste_roll_7d_mean"])


def test_models_share_held_out_dates_and_baselines_have_hand_worked_errors():
    frame = numbered_days(75)
    result = forecast.run_building("Example", frame)
    scores = result.scores.set_index("model")
    assert scores.loc["Persistence", "mae_kwh"] == pytest.approx(1)
    assert scores.loc["Seasonal naive", "rmse_kwh"] == pytest.approx(7)
    assert scores.loc["Persistence", "skill"] == pytest.approx(1 - 1 / 7)
    assert scores.loc["Seasonal naive", "skill"] == 0
    test_dates = result.predictions.pivot(index="date", columns="model", values="predicted_kwh")
    assert test_dates.notna().all().all()
    assert test_dates.index.is_monotonic_increasing
    assert test_dates.index[-1] == frame.index[-1].normalize()
    assert scores["n_test"].eq(len(test_dates)).all()
    assert test_dates["Persistence"].iloc[-1] == 74
    assert test_dates["Seasonal naive"].iloc[-1] == 68
    assert result.forecast_date == test_dates.index[-1] + pd.Timedelta(days=1)
    assert result.forecast_kwh >= 0

    # Perturb every test label. Later rolling forecasts may respond to newly
    # observed days, but fits, validation selection and the first forecast cannot.
    changed = frame.copy()
    changed.loc[test_dates.index[0]:, "power_w"] *= 10
    other = forecast.run_building("Example", changed)
    pd.testing.assert_frame_equal(result.importance, other.importance)
    assert result.ridge_alpha == other.ridge_alpha
    assert result.selected_model == other.selected_model == scores["validation_mae_kwh"].idxmin()
    pd.testing.assert_series_equal(scores["validation_mae_kwh"],
                                   other.scores.set_index("model")["validation_mae_kwh"])
    first = other.predictions.loc[other.predictions["date"] == test_dates.index[0]]
    assert first.set_index("model")["predicted_kwh"].sort_index().tolist() == test_dates.iloc[0].tolist()


def test_all_zero_target_keeps_observed_days_and_undefined_metrics():
    frame = numbered_days(60)
    frame["low_occupancy"] = False
    result = forecast.run_building("Facilities", frame)
    assert result.coverage["days_covered"] == 60
    assert result.coverage["days_with_low_occupancy"] == 0
    assert result.scores["mae_kwh"].eq(0).all()
    assert result.scores[["skill", "r2"]].isna().all().all()
    assert result.selected_model == "Persistence"
    assert result.forecast_kwh == 0

    # A poorly observed last day cannot silently turn into a zero tomorrow.
    partial = forecast.run_building("Facilities", frame.iloc[:-50])
    assert partial.selected_model == "Persistence"
    assert partial.forecast_kwh is None
    assert "waste_lag_1d" in partial.forecast_status


def test_duplicate_grid_readings_cannot_inflate_coverage():
    frame = numbered_days(1)
    with pytest.raises(ValueError, match="one reading"):
        forecast.daily_targets(pd.concat([frame, frame.iloc[:1]]))
