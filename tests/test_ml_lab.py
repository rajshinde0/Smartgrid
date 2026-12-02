import numpy as np
import pandas as pd
import pytest

from dashboard.ml_lab import fit_experiment


@pytest.mark.parametrize("model", ["Linear regression", "Random forest"])
def test_live_scores_use_all_test_rows_and_preview_uses_calendar_days(model):
    # A constant training target makes both estimators' correct prediction
    # known. The biggest test error occurs after a gap outside the preview.
    train = pd.DataFrame({"occupancy": range(10), "power_w": 2000},
                         index=pd.date_range("2016-01-01", periods=10, freq="10min", tz="Asia/Kolkata"))
    index = pd.to_datetime(["2017-04-01 23:50", "2017-04-07 23:50", "2017-04-08 00:00"])
    test = pd.DataFrame({"occupancy": [1, 2, 3], "power_w": [2000, 3000, 9000]},
                        index=index.tz_localize("Asia/Kolkata"))
    scores, preview = fit_experiment(train, test, model)
    assert scores["MAE_w"] == pytest.approx(8000 / 3)
    assert scores["RMSE_w"] == pytest.approx(np.sqrt(50e6 / 3))
    assert scores["R2"] == pytest.approx(1 - 50e6 / ((test.power_w - test.power_w.mean()) ** 2).sum())
    assert preview.index.equals(test.index[:2])
    assert preview["Predicted"].tolist() == [2.0, 2.0]
    assert preview["Measured"].tolist() == [2.0, 3.0]
