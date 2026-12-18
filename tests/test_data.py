from backend.data import validate
from backend.metrics import dashboard, summarize


def test_duplicate_conflict_and_independent_measurements():
    row = dict(date="2026-10-12", service="payments-api", region="ap-south-1",
               requests=92895, errors=280, p95_ms=167, cost_usd=92.04)
    disputed = dict(row, date="2026-10-19", requests=95398)
    data = validate([
        row, row.copy(), disputed,
        dict(disputed, service="Payments-API", requests=588035),
        dict(row, date="2026-10-15", p95_ms=None),
        dict(row, date="2026-10-09", cost_usd=-130.28, p95_ms=1389),
    ])
    rows = data.services["payments-api"]
    assert len(rows) == 3
    assert summarize(rows).requests == 3 * 92895
    assert summarize(rows).highest_p95_ms == 1389
    assert sum(r.p95_ms is None for r in rows) == 1
    assert any("conflicting" in note for note in data.issues)
    assert any("negative cost" in note for note in data.issues)


def test_weighted_rate_only_uses_valid_pairs_and_respects_filter():
    row = dict(date="2026-10-30", service="search", region="ap-southeast-1",
               requests=100, errors=10, p95_ms=225, cost_usd=10)
    data = validate([
        row, dict(row, service="ledger", requests=900, errors=0),
        dict(row, service="reports", requests=0, errors=0),
        dict(row, service="auth-api", requests=50, errors=51),
    ])
    latest = data.days[0]
    overall = dashboard(data, None).history[latest]
    assert overall.requests == 1050
    assert overall.rate_pct == 1
    assert dashboard(data, "search").history[latest].rate_pct == 10
    assert dashboard(data, "reports").history[latest].rate_pct is None
    assert dashboard(validate([]), None).history == {}
