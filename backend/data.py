import json
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Observation:
    day: date
    service: str
    region: str
    requests: int | None
    errors: int | None
    p95_ms: float | None


@dataclass
class Dataset:
    services: dict[str, list[Observation]]
    days: list[date]
    issues: list[str]


def identifier(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def count(value: object) -> int | None:
    # Keep integer counts exact across the JSON / JavaScript boundary.
    return value if type(value) is int and 0 <= value < 2**53 else None


def number(value: object) -> bool:
    if type(value) is float:
        return math.isfinite(value)
    return type(value) is int and abs(value) < 2**53


def validate(records: object) -> Dataset:
    if not isinstance(records, list):
        raise ValueError("Expected a list")

    seen = set()
    groups = defaultdict(list)
    dates = set()
    services = {}
    issues = []
    for i, row in enumerate(records, 1):
        if not isinstance(row, dict):
            issues.append(f"Row {i} excluded (expected an object).")
            continue
        service = identifier(row.get("service")).casefold()
        region = identifier(row.get("region"))
        try:
            day = date.fromisoformat(row.get("date"))
            if not service or not region or day.isoformat() != row["date"]:
                raise ValueError
        except (TypeError, ValueError):
            issues.append(f"Row {i} excluded (invalid date, service or region).")
            continue

        fingerprint = json.dumps(row, sort_keys=True)
        label = f"{day} · {service} · {region}"
        if fingerprint in seen:
            issues.append(f"{label} — exact duplicate counted once.")
            continue
        seen.add(fingerprint)
        dates.add(day)
        services.setdefault(service, [])
        groups[day, service, region].append(row)

    for (day, service, region), rows in groups.items():
        label = f"{day} · {service} · {region}"
        if len(rows) > 1:
            issues.append(f"{label} — {len(rows)} conflicting records excluded. Identity unresolved.")
            continue
        row = rows[0]
        requests = count(row.get("requests"))
        errors = count(row.get("errors"))
        if requests is not None and errors is not None and errors > requests:
            errors = None
        latency = row.get("p95_ms")
        if not number(latency) or latency < 0 or requests == 0:
            latency = None
        for field, value in (("requests", requests), ("errors", errors), ("p95_ms", latency)):
            if value is None:
                reason = "missing" if row.get(field) is None else "invalid or unsupported"
                issues.append(f"{label} — {field} {reason}.")
        cost = row.get("cost_usd")
        if not number(cost):
            issues.append(f"{label} — cost missing or invalid.")
        elif cost < 0:
            issues.append(f"{label} — negative cost ({cost} USD), unverified.")
        services[service].append(Observation(day, service, region, requests, errors, latency))

    if records and not dates:
        raise ValueError("No identifiable observations")
    for service, rows in services.items():
        observed = {r.day for r in rows}
        if len(observed) < len(dates):
            missing = len(dates) - len(observed)
            if missing == 1:
                issues.append(f"{service} — no usable record on {next(iter(dates - observed))}.")
            else:
                issues.append(f"{service} — no usable records on {missing} dates.")
    return Dataset(services, sorted(dates, reverse=True), issues)


def reject_constant(token: str):
    # Python otherwise accepts non-JSON constants such as NaN.
    raise ValueError(token)


def load(path: Path) -> Dataset:
    return validate(json.loads(path.read_bytes(), parse_constant=reject_constant))
