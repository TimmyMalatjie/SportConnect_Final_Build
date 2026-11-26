"""Pandas/numpy rollups that feed Chart.js ``chart_data`` payloads.

ORM querysets stay the source of truth; these helpers only reshape already
fetched point series into coarser frequencies (daily -> weekly/monthly).
"""
import pandas as pd

_FREQ_ALIASES = {"day": "D", "week": "W", "month": "ME", "W": "W", "D": "D"}


def resample_points(points, freq="W", value_key="value", date_key="date"):
    """Resample ``[{<date_key>, <value_key>, ...}]`` points.

    Returns ``[{"date": iso, "value": float}]``. Missing buckets are dropped
    (no zero-filling) so charts don't imply activity on empty days.
    """
    if not points:
        return []
    freq = _FREQ_ALIASES.get(freq, freq)
    frame = pd.DataFrame(points)
    frame["_date"] = pd.to_datetime(frame[date_key], errors="coerce")
    frame = frame.dropna(subset=["_date"]).sort_values("_date")
    if frame.empty:
        return []
    frame = frame.set_index("_date")
    summed = frame[value_key].resample(freq).sum().dropna()
    return [
        {"date": ts.date().isoformat(), "value": round(float(value), 4)}
        for ts, value in summed.items()
    ]


def resample_grouped(
    points, freq="W", group_key="unit", value_key="value", date_key="date"
):
    """Like :func:`resample_points` but keeps separate series per group.

    Returns ``{group_value: [{date, value}, ...]}`` — used for metrics that
    mix units (e.g. minutes vs kilometres) in one queryset.
    """
    if not points:
        return {}
    result = {}
    frame = pd.DataFrame(points)
    for group, chunk in frame.groupby(group_key):
        result[str(group)] = resample_points(
            chunk.to_dict("records"),
            freq=freq,
            value_key=value_key,
            date_key=date_key,
        )
    return result
