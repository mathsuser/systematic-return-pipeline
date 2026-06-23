import pandas as pd

from return_pipeline.returns import compute_return_panels


def test_compute_monthly_return_panels():
    idx = pd.to_datetime(["2024-01-31", "2024-02-29", "2024-03-31"])
    close = pd.DataFrame({"LQD": [100.0, 101.0, 103.0]}, index=idx)
    adj = pd.DataFrame({"LQD": [100.0, 102.0, 105.0]}, index=idx)
    div = pd.DataFrame({"LQD": [0.0, 1.0, 1.0]}, index=idx)

    panels = compute_return_panels(close, adj, div, frequency="monthly")

    assert round(float(panels.basic_returns.loc["2024-02-29", "LQD"]), 6) == 0.01
    assert round(float(panels.total_returns.loc["2024-02-29", "LQD"]), 6) == 0.02
    assert round(float(panels.dividends.loc["2024-02-29", "LQD"]), 6) == 0.01
