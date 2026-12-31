"""Synthetic randomized experiment, SQL aggregations and statistical calculations."""

import csv
import math
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("impressions", "clicks", "leads", "conversions", "spend_cents", "revenue_cents")
FIELDS = ("day", "channel", "variant", *KEYS)
CHANNELS = ("LinkedIn", "Instagram", "Search")
SCHEMA = """
CREATE TABLE performance (
 day TEXT NOT NULL, channel TEXT NOT NULL, variant TEXT NOT NULL CHECK(variant IN ('A','B')),
 impressions INTEGER NOT NULL CHECK(impressions >= 0),
 clicks INTEGER NOT NULL CHECK(clicks BETWEEN 0 AND impressions),
 leads INTEGER NOT NULL CHECK(leads BETWEEN 0 AND clicks),
 conversions INTEGER NOT NULL CHECK(conversions BETWEEN 0 AND leads),
 spend_cents INTEGER NOT NULL CHECK(spend_cents >= 0),
 revenue_cents INTEGER NOT NULL CHECK(revenue_cents >= 0),
 PRIMARY KEY(day,channel,variant)
);
"""


def _binomial(rng, n, p):
    return sum(rng.random() < p for _ in range(n))


def simulate(days=30, seed=42):
    if not 1 <= days <= 365:
        raise ValueError("days deve estar entre 1 e 365.")
    # Reproduction of synthetic data only; not a security token.
    rng = random.Random(seed)  # nosec B311
    baseline = {"LinkedIn": 0.038, "Instagram": 0.030, "Search": 0.055}
    rows = []
    for i in range(days):
        day = (date(2024, 10, 25) + timedelta(days=i)).isoformat()
        for channel in CHANNELS:
            # Balanced independent synthetic impressions per day/channel and variant.
            impressions = rng.randint(700, 1300)
            for variant in ("A", "B"):
                clicks = _binomial(
                    rng,
                    impressions,
                    baseline[channel] * (1.10 if variant == "B" else 1),
                )
                leads = _binomial(rng, clicks, 0.35 if variant == "B" else 0.30)
                conversions = _binomial(rng, leads, 0.28 if variant == "B" else 0.22)
                spend = (
                    impressions * {"LinkedIn": 6, "Instagram": 3, "Search": 5}[channel]
                )
                revenue = conversions * 19900  # fictional unit price R$ 199
                rows.append(
                    dict(
                        zip(
                            FIELDS,
                            (
                                day,
                                channel,
                                variant,
                                impressions,
                                clicks,
                                leads,
                                conversions,
                                spend,
                                revenue,
                            ),
                        )
                    )
                )
    return rows


def export_csv(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return [
            {k: int(v) if k in KEYS else v for k, v in row.items()}
            for row in csv.DictReader(f)
        ]


def aggregate(rows):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO performance VALUES (?,?,?,?,?,?,?,?,?)",
            [tuple(row[k] for k in FIELDS) for row in rows],
        )
        marts = {}
        for name in ("channel_summary", "variant_summary", "daily_summary"):
            marts[name] = [
                dict(r)
                for r in db.execute(
                    (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")
                )
            ]
        return marts
    finally:
        db.close()


def _ratio(num, den):
    return num / den if den else None


def metrics(row):
    return {
        "ctr": _ratio(row["clicks"], row["impressions"]),
        "cpc": _ratio(row["spend_cents"] / 100, row["clicks"]),
        "conversion_rate": _ratio(row["conversions"], row["impressions"]),
        "cpa": _ratio(row["spend_cents"] / 100, row["conversions"]),
        "roas": _ratio(row["revenue_cents"], row["spend_cents"]),
    }


def totals(rows):
    return {key: sum(row[key] for row in rows) for key in KEYS}


def ab_test(a, b, alpha=0.05):
    """Two-proportion z-test; primary metric = conversions / impressions.

    Assumes independent randomized impressions, fixed horizon, no repeated viewers.
    The example's synthetic data meet the design by construction, not real evidence.
    """
    n1, n2 = a["impressions"], b["impressions"]
    x1, x2 = a["conversions"], b["conversions"]
    if not (n1 and n2 and 0 <= x1 <= n1 and 0 <= x2 <= n2):
        return {"status": "INSUFFICIENT_DATA"}
    p1, p2 = x1 / n1, x2 / n2
    if min(x1, x2, n1 - x1, n2 - x2) < 10:
        return {"status": "INSUFFICIENT_DATA", "rate_a": p1, "rate_b": p2}
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    diff = p2 - p1
    z = diff / se
    p_value = math.erfc(abs(z) / math.sqrt(2))
    se_ci = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    # 95% CI by design; alpha controls test only (default = .05).
    return {
        "status": "SIGNIFICANT" if p_value < alpha else "NOT_SIGNIFICANT",
        "rate_a": p1,
        "rate_b": p2,
        "difference": diff,
        "relative_lift": diff / p1,
        "p_value": p_value,
        "ci95_low": diff - 1.959964 * se_ci,
        "ci95_high": diff + 1.959964 * se_ci,
        "winner": ("B" if diff > 0 else "A") if p_value < alpha else None,
    }
