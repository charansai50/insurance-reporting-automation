"""Seed a self-contained SQLite warehouse with a synthetic travel-insurance book.

This stands in for the production data warehouse so the pipeline runs with zero
external setup. In a real deployment you would point REPORTING_DB / the connection
at the actual warehouse (e.g. the PostgreSQL star schema from the companion
`travel-insurance-bi` project) and delete this module.
"""
from __future__ import annotations
import math
import random
import sqlite3
from datetime import date, timedelta

from .config import DB_PATH

RANDOM_SEED = 42

PRODUCTS = [
    # (plan, trip_type, tier, base_premium, weight)
    ("Single Trip Basic",         "Single Trip",       "Basic",    18.0, 0.22),
    ("Single Trip Silver",        "Single Trip",       "Silver",   32.0, 0.18),
    ("Single Trip Gold",          "Single Trip",       "Gold",     55.0, 0.12),
    ("Annual Multi-Trip Silver",  "Annual Multi-Trip", "Silver",  119.0, 0.16),
    ("Annual Multi-Trip Gold",    "Annual Multi-Trip", "Gold",    189.0, 0.14),
    ("Annual Multi-Trip Platinum","Annual Multi-Trip", "Platinum",289.0, 0.08),
    ("Backpacker Gold",           "Backpacker",        "Gold",    132.0, 0.10),
]
CHANNELS = [("Website", 0.42), ("Mobile App", 0.22), ("Broker", 0.16),
            ("Call Centre", 0.12), ("Travel Partner", 0.08)]
DESTINATIONS = [
    # (country, region, risk_tier, risk_mult, weight)
    ("Spain", "Europe", "Low", 1.0, 0.14), ("France", "Europe", "Low", 1.0, 0.11),
    ("Italy", "Europe", "Low", 1.0, 0.10), ("Greece", "Europe", "Low", 1.0, 0.07),
    ("United States", "North America", "Medium", 1.4, 0.12),
    ("Canada", "North America", "Medium", 1.4, 0.06),
    ("Thailand", "Asia", "Medium", 1.4, 0.09), ("Japan", "Asia", "Medium", 1.4, 0.07),
    ("UAE", "Middle East", "Medium", 1.4, 0.05), ("Mexico", "Latin America", "Medium", 1.4, 0.05),
    ("South Africa", "Africa", "High", 2.1, 0.04), ("Nepal", "Asia", "High", 2.1, 0.03),
    ("Peru", "Latin America", "High", 2.1, 0.03),
]
CLAIM_TYPES = [
    # (type, cum_prob, base_severity)
    ("Medical", 0.45, 1000.0), ("Trip Cancellation", 0.65, 530.0),
    ("Baggage", 0.80, 225.0), ("Travel Delay", 0.92, 115.0), ("Repatriation", 1.0, 5250.0),
]
SEASON = {1: 0.45, 2: 0.45, 3: 0.60, 4: 0.70, 5: 0.80, 6: 0.95,
          7: 1.00, 8: 0.95, 9: 0.70, 10: 0.65, 11: 0.60, 12: 0.85}
COMMISSION = {"Website": 0.05, "Mobile App": 0.05, "Broker": 0.18,
              "Call Centre": 0.08, "Travel Partner": 0.15}

SCHEMA = """
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS policies;

CREATE TABLE policies (
    policy_id      INTEGER PRIMARY KEY,
    policy_number  TEXT UNIQUE NOT NULL,
    sale_date      TEXT NOT NULL,
    start_date     TEXT NOT NULL,
    end_date       TEXT NOT NULL,
    product        TEXT NOT NULL,
    trip_type      TEXT NOT NULL,
    coverage_tier  TEXT NOT NULL,
    channel        TEXT NOT NULL,
    destination    TEXT NOT NULL,
    region         TEXT NOT NULL,
    risk_tier      TEXT NOT NULL,
    gross_premium  REAL NOT NULL,
    net_premium    REAL NOT NULL,
    status         TEXT NOT NULL
);
CREATE INDEX ix_pol_sale ON policies(sale_date);

CREATE TABLE claims (
    claim_id        INTEGER PRIMARY KEY,
    claim_number    TEXT UNIQUE NOT NULL,
    policy_id       INTEGER NOT NULL REFERENCES policies(policy_id),
    claim_type      TEXT NOT NULL,
    claim_date      TEXT NOT NULL,
    reported_date   TEXT NOT NULL,
    claim_amount    REAL NOT NULL,
    paid_amount     REAL NOT NULL,
    status          TEXT NOT NULL,
    settlement_days INTEGER NOT NULL
);
CREATE INDEX ix_clm_date ON claims(claim_date);
CREATE INDEX ix_clm_type ON claims(claim_type);
"""


def _weighted(rng: random.Random, items):
    r, acc = rng.random(), 0.0
    total = sum(w for *_, w in items)
    for *rest, w in items:
        acc += w / total
        if r < acc:
            return rest
    return list(items[-1][:-1])


def seed(db_path=DB_PATH, n_policies: int = 30000,
         start: date = date(2025, 1, 1), end: date | None = None) -> dict:
    """Build the sample warehouse. Deterministic (fixed seed) for reproducibility."""
    end = end or date.today()
    rng = random.Random(RANDOM_SEED)
    span = (end - start).days

    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)

    policies, claims = [], []
    pid = 0
    cid = 0
    for _ in range(n_policies):
        # seasonal rejection sampling for the sale date
        while True:
            d = start + timedelta(days=rng.randint(0, span))
            if rng.random() < SEASON[d.month]:
                break
        plan, trip_type, tier, base = _weighted(rng, PRODUCTS)
        (channel,) = (_weighted(rng, CHANNELS) or ["Website"])
        country, region, risk, risk_mult = _weighted(rng, DESTINATIONS)

        lag = rng.randint(1, 45)
        startd = d + timedelta(days=lag)
        if trip_type == "Single Trip":
            dur = rng.randint(3, 21)
        elif trip_type == "Backpacker":
            dur = rng.randint(21, 120)
        else:
            dur = 365
        endd = startd + timedelta(days=dur)

        dur_factor = 1.0 if trip_type == "Annual Multi-Trip" else 1.0 + rng.random() * 0.6
        gross = round(base * risk_mult * dur_factor * (0.9 + rng.random() * 0.25), 2)
        comm = COMMISSION[channel]
        net = round(gross * (1 - comm), 2)
        status = "CANCELLED" if rng.random() < 0.04 else (
            "EXPIRED" if endd < end else "ACTIVE")

        pid += 1
        policies.append((pid, f"POL{d.year}{pid:07d}", d.isoformat(), startd.isoformat(),
                         endd.isoformat(), plan, trip_type, tier, channel, country,
                         region, risk, gross, net, status))

        # claims — frequency by risk tier
        p_claim = {"Low": 0.06, "Medium": 0.11, "High": 0.20}[risk]
        n_claims = (2 if rng.random() < 0.12 else 1) if rng.random() < p_claim else 0
        for _c in range(n_claims):
            cr = rng.random()
            ctype, base_sev = next((t, s) for t, cum, s in CLAIM_TYPES if cr < cum)
            claim_dt = startd + timedelta(days=rng.randint(0, max(dur, 1)))
            if claim_dt > end:
                continue
            report_dt = claim_dt + timedelta(days=rng.randint(0, 14))
            amount = round(base_sev * (-math.log(1 - rng.random() * 0.999)), 2)
            sr = rng.random()
            if sr < 0.70:
                cstatus, paid = "PAID", round(amount * (0.7 + rng.random() * 0.3), 2)
            elif sr < 0.82:
                cstatus, paid = "APPROVED", amount
            elif sr < 0.92:
                cstatus, paid = "OPEN", 0.0
            else:
                cstatus, paid = "DECLINED", 0.0
            cid += 1
            claims.append((cid, f"CLM{cid:08d}", pid, ctype, claim_dt.isoformat(),
                           report_dt.isoformat(), amount, paid, cstatus,
                           (report_dt - claim_dt).days))

    conn.executemany(
        "INSERT INTO policies VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", policies)
    conn.executemany(
        "INSERT INTO claims VALUES (?,?,?,?,?,?,?,?,?,?)", claims)
    conn.commit()
    conn.close()
    return {"policies": len(policies), "claims": len(claims),
            "start": start.isoformat(), "end": end.isoformat(), "db": str(db_path)}


if __name__ == "__main__":
    info = seed()
    print(f"Seeded {info['policies']:,} policies and {info['claims']:,} claims "
          f"({info['start']} → {info['end']}) into {info['db']}")
