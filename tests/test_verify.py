"""The independent checks of the published site must pass on what is committed."""

from __future__ import annotations

import pytest

pytest.importorskip("scipy")

from src import verify  # noqa: E402


@pytest.fixture(scope="module")
def report() -> dict:
    return verify.run()


def test_every_check_ran(report):
    assert report["total"] == len(verify.CHECKS)
    assert all(c["detail"] for c in report["checks"])


# The accuracy file and the forecast log are both rewritten by every pipeline
# run, so that check is only meaningful right after one; the pipeline runs it.
@pytest.mark.parametrize("check_id", [c[0] for c in verify.CHECKS if c[0] != "accuracy"])
def test_check_passes(report, check_id):
    check = next(c for c in report["checks"] if c["id"] == check_id)
    assert check["ok"], check["detail"]


def test_linear_programme_agrees_with_a_case_solved_by_hand():
    import numpy as np

    # Two hours, buy at 1 and sell at 3, no losses: one kWh moved earns 2.
    net = np.zeros(2)
    bill = verify._lp_bill(net, np.array([1.0, 3.0]), np.array([1.0, 3.0]), 1.0, 1.0, 1.0, 0.0)
    assert bill == pytest.approx(-2.0)


def test_accuracy_check_agrees_with_scoring_across_the_dst_change(monkeypatch):
    """A window that starts in summer time and ends in winter time.

    The check once read generated_at with its fixed +01:00 offset, started the
    window an hour late and missed the first hour the scoring counted.
    """
    from datetime import timedelta

    from src.evaluate.score import evaluate
    from src.timeutil import horizon_hours, hour_range, iso, parse_iso

    model = "lightgbm_v2"
    now = parse_iso("2026-12-28T13:34:19+01:00")
    issued = parse_iso("2026-09-28T10:16:27+02:00")
    hours = hour_range(issued, issued + timedelta(days=7))
    forecasts = [
        {"issued_at": iso(issued), "model_id": model, "zone": "SE1", "ts": iso(h),
         "horizon_h": horizon_hours(issued, h), "p10": 0.0, "p50": 10.0, "p90": 20.0}
        for h in hours
    ]
    actuals = [{"zone": "SE1", "ts": iso(h), "price_eur_mwh": 12.0} for h in hours]
    published = evaluate(forecasts, actuals, [model], now=now, default_id=model)
    assert published["scored_from"] == "2026-09-29T14:00:00+02:00"

    monkeypatch.setattr(verify, "_read", lambda name: published)
    result = verify.check_accuracy(forecasts, actuals)
    assert result["ok"], result["detail"]
