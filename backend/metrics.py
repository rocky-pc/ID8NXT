from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from pydantic import BaseModel

from .data import Dataset, Observation


class Metrics(BaseModel):
    requests: int | None
    errors: int | None
    rate_pct: float | None
    highest_p95_ms: float | None
    slowest: str | None
    coverage: int
    partial: bool


class Signal(BaseModel):
    service: str
    previous_rate: float
    current_rate: float
    previous_median_ms: float
    current_median_ms: float


class Dashboard(BaseModel):
    services: list[str]
    snapshot: dict[str, Metrics]
    history: dict[date, Metrics]
    issues: list[str]
    signal: Signal | None
    comparable: int
    windows: list[date]


def compare(rows: list[Observation], windows: list[date]) -> Signal | None:
    if not windows:
        return None
    previous, current, end = windows
    days = [r for r in rows if previous <= r.day <= end]
    # Require one observation per day in a consistent region.
    if (len(days) != 14 or len({r.day for r in days}) != 14
            or len({r.region for r in days}) != 1
            or any(not r.requests or r.errors is None or r.p95_ms is None for r in days)):
        return None
    before = [r for r in days if r.day < current]
    after = [r for r in days if r.day >= current]
    return Signal(
        service=days[0].service,
        previous_rate=summarize(before).rate_pct,
        current_rate=summarize(after).rate_pct,
        previous_median_ms=median(r.p95_ms for r in before),
        current_median_ms=median(r.p95_ms for r in after),
    )


def summarize(rows: list[Observation]) -> Metrics:
    volumes = [r.requests for r in rows if r.requests is not None]
    paired = [r for r in rows if r.requests is not None and r.errors is not None]
    denominator = sum(r.requests for r in paired)
    errors = sum(r.errors for r in paired) if paired else None
    latencies = [r for r in rows if r.p95_ms is not None]
    peak = max(latencies, key=lambda r: r.p95_ms, default=None)
    return Metrics(
        requests=sum(volumes) if volumes else None,
        errors=errors,
        rate_pct=100 * errors / denominator if denominator else None,
        highest_p95_ms=peak.p95_ms if peak else None,
        slowest=peak.service if peak else None,
        coverage=len({r.service for r in rows}),
        partial=len(paired) < len(rows) or len(latencies) < len(rows),
    )


def dashboard(data: Dataset, service: str | None) -> Dashboard:
    services = sorted(data.services)
    selected = [service] if service else services
    daily = defaultdict(list)
    snapshot = {}
    windows = []
    if len(data.days) >= 14:
        windows = [data.days[0] - timedelta(days=n) for n in (13, 6, 0)]
    signal = None
    comparable = 0
    largest_rise = 0
    for name in selected:
        comparison = compare(data.services[name], windows)
        if comparison:
            comparable += 1
            rise = comparison.current_rate - comparison.previous_rate
            if rise > largest_rise and comparison.current_median_ms > comparison.previous_median_ms:
                largest_rise = rise
                signal = comparison
        latest = []
        for row in data.services[name]:
            daily[row.day].append(row)
            if row.day == data.days[0]:
                latest.append(row)
        snapshot[name] = summarize(latest)
    history = {day: summarize(daily[day]) for day in data.days}
    return Dashboard(services=services, snapshot=snapshot, signal=signal,
                     windows=windows, comparable=comparable,
                     history=history, issues=data.issues)
