"""Model registry. Adding a model is one new file plus one line in BASE_MODELS."""

from __future__ import annotations

from .ensemble import Ensemble
from .horizon_hybrid import HorizonHybrid
from .lightgbm_v1 import LightGbmV1
from .lightgbm_v2 import LightGbmV2
from .lightgbm_v3 import LightGbmV3
from .lightgbm_v4 import LightGbmV4
from .market_scaled import MarketScaled
from .official import Official
from .recency_scaled import RecencyScaled
from .relative_scaled import RelativeScaled
from .seasonal_naive import SeasonalNaive
from .shrunk_scaled import ShrunkScaled
from .v2_v3_blend import V2V3Blend
from .weather_scaled import WeatherScaled

# Models the pipeline runs directly, in order.
BASE_MODELS = [
    SeasonalNaive(),
    WeatherScaled(),
    ShrunkScaled(),
    RecencyScaled(),
    RelativeScaled(),
    LightGbmV1(),
    LightGbmV2(),
    LightGbmV3(),  # candidate: trained on forecasts of the right age, retrained weekly
    LightGbmV4(),  # candidate from 2026-11-19: level-blind target, own model for lead 1
]

# Derived models are built from base-model output after the base pass.
DERIVED_MODELS = [
    Ensemble(),
    MarketScaled(),  # measured live from 2026-09; no futures history to back-test
    HorizonHybrid(),
    V2V3Blend(),  # candidate from 2026-11-05; ramp chosen in hindsight, measured forward
]

MODELS = [*BASE_MODELS, *DERIVED_MODELS]

# Chosen by measurement, not by taste. Over 437 224 out-of-sample hours across
# sixteen quarters (src/research/backtest.py --issue-every 2):
#   seasonal_naive          MAE 29.87    0.0 %
#   weather_scaled          MAE 28.34   +5.1 %
#   ensemble (0.35/0.65)    MAE 28.70   +3.9 %
#   shrunk_scaled           MAE 25.94  +13.2 %   <- default
#
# Live scoring is the only measurement that applies the auction cutoff to real
# issued forecasts, and it is lower everywhere because the back-test feeds models
# ERA5 reanalysis. In September 2026, over 16 724 scored hours, shrunk_scaled
# averaged 41.9 EUR/MWh against 45.2 for the reference — 7.4 % better, not 13 %.
#
# No per-model live table is frozen here on purpose: the last one in this comment
# read 16.8 / 18.9 / 33.8 for the first three horizons and had drifted to
# 39.1 / 40.0 / 41.9 without anyone noticing. api/v1/accuracy.json carries those
# numbers and keeps them current.
#
# recency_scaled was briefly the default on the strength of a back-test that did
# not apply the cutoff, and so credited it for hours whose price the exchange had
# already published. Its first weeks live were poor; over a longer record it has
# been better than shrunk_scaled on days 1-2. Neither statement is frozen here:
# api/v1/accuracy.json has the current numbers.
#
# horizon_hybrid became the default on 2026-10-02, five days after lightgbm_v2
# was first logged. The evidence for days 1-2 was strong and has held (about
# 47 % better than the reference). For days 3-7 there was almost none, and on
# the hours every horizon forecast the blend has so far been WORSE than
# lightgbm_v2 alone. It stays the default until the rule below says otherwise,
# because nine days is not a measurement either way.
#
# THE RULE (src/evaluate/score.py, promotion_table): a model replaces the default
# only after 21 shared delivery days, with the 90 % interval on the difference in
# MAE wholly below zero overall and not wholly above zero at any horizon. The
# interval resamples whole delivery days. accuracy.json carries the verdict.
#
# lightgbm_v2 met the rule on 2026-10-28, the first model to do so: over 27
# shared delivery days its MAE was 0.89 EUR/MWh below horizon_hybrid's, 90 %
# interval -1.71 to -0.19, and not worse at any horizon. The blend's 40 %
# market level beyond 72 h was costing accuracy. horizon_hybrid stays logged as
# a candidate under its unchanged definition.
#
# v2's own band was too narrow to publish (68 % coverage, 59 % on days 6-7), so
# the default lends it horizon_hybrid's band width around v2's p50; see
# horizon_hybrid.borrow_band. On the same hours that covered 82 %.
#
# lightgbm_v4 is logged as a candidate from 2026-11-19. v2's trees had learned
# that a high level reverts (asked directly, its q50 at 96 h in SE4 adds -36 at
# a level of 200 and -98 at 280), and through the autumn 2026 shortage its SE4
# bias reached -55 EUR/MWh. v4 sees no price level and fits lead 1 on its own;
# in the walk-forward, against v3 refitted on the same folds and both trained on
# weather of the right age, 28.8 vs 31.7 and better at every lead. The shipped
# v4 is trained on the newest weather and scored 28.3. That is a hindcast; the
# rule above decides.
DEFAULT_MODEL_ID = "lightgbm_v2"
REFERENCE_MODEL_ID = "seasonal_naive"  # skill is measured against this one

# When the model behind an id last changed. Forecasts issued before this are a
# different model's and are not scored under the id. horizon_hybrid was 100 %
# market level beyond 72 h until commit 192840f made it 60 % LightGBM.
#
# On 2026-11-19 the temperature term in weather_scaled.compute_scale changed
# sign: it had lowered the price in a cold spell. That redefines every model
# built on the scale — weather_scaled, shrunk_scaled and recency_scaled
# directly, ensemble, market_scaled and horizon_hybrid through them — and
# horizon_hybrid is the band donor below, so v2's published band changes too.
# On the back-test hours that have weather (a third of them, from 2022-08-30),
# flipping it took the MAE from 30.69 to 30.12, -1.9 %: SE1 1.0, SE2 1.2,
# SE3 3.3, SE4 1.6 %. (First recorded as 1 % everywhere, 19.16 -> 18.96, which
# was diluted by the hours without weather.)
TEMP_SIGN_FIXED = "2026-11-19T17:32:00+01:00"
MODEL_DEFINED_SINCE = {
    "weather_scaled": TEMP_SIGN_FIXED,
    "shrunk_scaled": TEMP_SIGN_FIXED,
    "recency_scaled": TEMP_SIGN_FIXED,
    "ensemble": TEMP_SIGN_FIXED,
    "market_scaled": TEMP_SIGN_FIXED,
    "horizon_hybrid": TEMP_SIGN_FIXED,
}

# Models that publish another model's band width around their own p50, and the
# donor. Applied after the derived pass, so the donor itself is built from the
# raw quantiles.
BAND_BORROWED_FROM = {
    "lightgbm_v2": "horizon_hybrid",
}

# When a model's band last changed while its p50 did not. Its MAE record stands;
# coverage is scored only on forecasts issued since.
BAND_DEFINED_SINCE = {
    "lightgbm_v2": TEMP_SIGN_FIXED,  # its donor changed; first borrowed 2026-10-28 14:30
}

OFFICIAL = Official()


def model_ids() -> list[str]:
    return [model.id for model in MODELS]


def get_model(model_id: str):
    for model in MODELS:
        if model.id == model_id:
            return model
    raise KeyError(model_id)


def describe_models() -> list[dict]:
    """Payload for api/v1/models.json and modeller.html."""
    return [
        {
            "id": model.id,
            "name_sv": model.name_sv,
            "description_sv": model.description_sv,
            "quantiles": bool(model.quantiles),
            "derived": bool(model.derived),
            "is_default": model.id == DEFAULT_MODEL_ID,
            "is_reference": model.id == REFERENCE_MODEL_ID,
        }
        for model in MODELS
    ]
