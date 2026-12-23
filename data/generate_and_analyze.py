#!/usr/bin/env python3
"""
Northstar Retail - E-Commerce Returns & Refund Automation (Business Analysis pack)

Self-contained pipeline using only the Python standard library + sqlite3:
  1. Generates a deterministic SYNTHETIC dataset of 5,000 return requests
     (As-Is baseline + simulated To-Be outcome for each request).
  2. Loads it into an in-memory SQLite database and runs sql/kpi_queries.sql to
     compute baseline vs. target KPIs.
  3. Runs a 3-year ROI / NPV / payback model with Conservative / Base /
     Optimistic scenarios.
  4. Validates artifacts/requirements_traceability_matrix.csv against the
     markdown docs (ID existence + 100% forward/backward coverage).
  5. Writes artifacts/*.csv and artifacts/analysis_summary.md.

Run from the repository root:  python3 data/generate_and_analyze.py
Exit code 0 = success and RTM validation passed; 1 = validation failure.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import os
import random
import re
import sqlite3
import sys
import warnings
from collections import Counter, OrderedDict

warnings.simplefilter("error")  # any warning fails the run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
SQL_FILE = os.path.join(ROOT, "sql", "kpi_queries.sql")
ART_DIR = os.path.join(ROOT, "artifacts")
RTM_FILE = os.path.join(ART_DIR, "requirements_traceability_matrix.csv")
DOCS_DIR = os.path.join(ROOT, "docs")

SEED = 20261223
N_RETURNS = 5000

# ---------------------------------------------------------------------------
# SYNTHETIC ASSUMPTIONS (all values below are modelling assumptions, not
# measured Northstar data; Northstar Retail is a fictional company).
# ---------------------------------------------------------------------------
ASSUMPTIONS = OrderedDict([
    ("agent_cost_per_hour_gbp", 18.00),          # fully loaded returns-agent cost
    ("contact_cost_gbp", 4.50),                 # cost of one customer status contact
    ("annual_return_volume", 20000),            # 4 quarters x 5,000 synthetic returns
    ("implementation_cost_gbp", 145000.00),     # one-off build + change cost
    ("annual_run_cost_gbp", 22000.00),          # licences, support, model monitoring
    ("discount_rate", 0.10),
    ("asis_sla_hours", 120.0),                  # As-Is target: refund within 5 days of receipt
])

SCENARIOS = OrderedDict([
    # name: (benefit realisation factor, steady-state auto-approval uplift pp, cost factor)
    ("Conservative", (0.75, -10.0, 1.15)),
    ("Base", (1.00, 0.0, 1.00)),
    ("Optimistic", (1.15, 5.0, 1.00)),
])
RAMP_YEAR1 = 0.85  # hypercare / phased roll-out realisation in year 1

CHANNELS = [("Online - delivered", 0.55), ("Online - return to store", 0.20),
            ("Store purchase", 0.15), ("Marketplace", 0.10)]
CATEGORIES = [("Apparel", 0.34), ("Footwear", 0.16), ("Home", 0.18),
              ("Electronics", 0.14), ("Beauty", 0.10), ("Accessories", 0.08)]
REASONS = [("Size / fit", 0.30), ("Changed mind", 0.24), ("Not as described", 0.14),
           ("Damaged on arrival", 0.12), ("Wrong item sent", 0.08),
           ("Faulty", 0.09), ("Late delivery", 0.03)]
PAYMENTS = [("Card", 0.62), ("PayPal", 0.18), ("Gift card", 0.08),
            ("BNPL", 0.09), ("Cash (store)", 0.03)]


def pick(rng: random.Random, choices):
    x = rng.random()
    acc = 0.0
    for name, p in choices:
        acc += p
        if x <= acc:
            return name
    return choices[-1][0]


def r2(x):
    return round(x + 1e-12, 2)


# ---------------------------------------------------------------------------
# 1. Synthetic data generation
# ---------------------------------------------------------------------------
def generate_dataset() -> list[dict]:
    rng = random.Random(SEED)
    start = dt.datetime(2026, 1, 5, 8, 0)  # Monday
    rows = []
    for i in range(1, N_RETURNS + 1):
        # spread across 13 weeks (one quarter)
        day_offset = rng.randrange(0, 91)
        ts = start + dt.timedelta(days=day_offset, minutes=rng.randrange(0, 14 * 60))
        channel = pick(rng, CHANNELS)
        category = pick(rng, CATEGORIES)
        reason = pick(rng, REASONS)
        payment = pick(rng, PAYMENTS)
        value = max(5.0, rng.lognormvariate(math.log(42), 0.75))
        if category == "Electronics":
            value *= 1.9
        value = r2(min(value, 1500.0))
        days_since_delivery = min(90, int(rng.expovariate(1 / 14)) + 1)
        prior_returns_12m = min(20, int(rng.expovariate(1 / 1.6)))
        item_condition_ok = 1 if rng.random() > 0.11 else 0
        order_matched = 1 if rng.random() > 0.035 else 0
        photo_evidence = 1 if rng.random() < 0.62 else 0
        customer_risk_score = min(100, max(0, int(rng.gauss(22, 16) + prior_returns_12m * 3)))
        is_fraud_signal = 1 if (customer_risk_score >= 70 or
                                (prior_returns_12m >= 8 and rng.random() < 0.5)) else 0

        # ---------------- As-Is (manual) ----------------
        # Every request is logged, queued, checked by an agent; refund released in finance batch.
        queue_h = rng.lognormvariate(math.log(30), 0.55)          # backlog before an agent picks it up
        check_h = rng.lognormvariate(math.log(9), 0.5)
        weekend_delay = 48 if (ts + dt.timedelta(hours=queue_h)).weekday() >= 4 and rng.random() < 0.7 else 0
        finance_batch_h = rng.uniform(12, 36)
        asis_touches = 2 + (1 if rng.random() < 0.38 else 0) + (1 if rng.random() < 0.15 else 0) + \
            (1 if not order_matched else 0)
        asis_handle_min = sum(rng.uniform(4.5, 9.5) for _ in range(asis_touches))
        missing_info = (not order_matched) or (reason in ("Damaged on arrival", "Faulty") and not photo_evidence and rng.random() < 0.5)
        if missing_info:
            queue_h += rng.uniform(24, 72)  # waiting for customer to supply info
        asis_cycle_h = queue_h + check_h + weekend_delay + finance_batch_h
        # customer chases status
        p_contact = 0.10 + 0.30 * min(1.0, asis_cycle_h / 168) + (0.15 if missing_info else 0)
        asis_contacts = sum(1 for _ in range(3) if rng.random() < p_contact / 1.6)
        asis_rework = 1 if rng.random() < (0.045 + (0.05 if payment in ("Gift card", "BNPL") else 0)) else 0
        if asis_rework:
            asis_cycle_h += rng.uniform(24, 96)

        # ---------------- To-Be (rules-based triage) ----------------
        within_window = days_since_delivery <= 30
        policy_ok = within_window or reason in ("Damaged on arrival", "Wrong item sent", "Faulty")
        if is_fraud_signal or (value > 400 and prior_returns_12m >= 5):
            route = "Fraud escalation"
        elif (policy_ok and order_matched and item_condition_ok and value <= 150
              and customer_risk_score < 55 and prior_returns_12m <= 4
              and not (reason in ("Damaged on arrival", "Faulty") and not photo_evidence)):
            route = "Auto-approve"
        else:
            route = "Manual review"

        if route == "Auto-approve":
            # instant refund on carrier first scan / store drop-off
            tobe_cycle_h = rng.uniform(0.2, 6.0) if channel != "Online - delivered" else rng.uniform(6, 40)
            tobe_touches = 0
            tobe_handle_min = 0.0
            tobe_sla_h = 48.0
        elif route == "Manual review":
            tobe_cycle_h = rng.lognormvariate(math.log(20), 0.45) + (rng.uniform(6, 30) if missing_info else 0)
            tobe_touches = 1 + (1 if rng.random() < 0.25 else 0)
            tobe_handle_min = sum(rng.uniform(4.0, 8.0) for _ in range(tobe_touches))
            tobe_sla_h = 72.0
        else:
            tobe_cycle_h = rng.lognormvariate(math.log(50), 0.5)
            tobe_touches = 2 + (1 if rng.random() < 0.4 else 0)
            tobe_handle_min = sum(rng.uniform(8.0, 15.0) for _ in range(tobe_touches))
            tobe_sla_h = 120.0
        p_contact_t = 0.03 + 0.20 * min(1.0, tobe_cycle_h / 168) + (0.08 if route == "Fraud escalation" else 0)
        tobe_contacts = sum(1 for _ in range(2) if rng.random() < p_contact_t / 1.4)
        tobe_rework = 1 if rng.random() < (0.012 if route == "Auto-approve" else 0.02) else 0
        if tobe_rework:
            tobe_cycle_h += rng.uniform(12, 48)

        rows.append(OrderedDict([
            ("return_id", f"RMA-{i:05d}"),
            ("request_ts", ts.strftime("%Y-%m-%d %H:%M")),
            ("channel", channel),
            ("category", category),
            ("return_reason", reason),
            ("payment_method", payment),
            ("item_value_gbp", f"{value:.2f}"),
            ("days_since_delivery", days_since_delivery),
            ("prior_returns_12m", prior_returns_12m),
            ("customer_risk_score", customer_risk_score),
            ("order_matched", order_matched),
            ("item_condition_ok", item_condition_ok),
            ("photo_evidence", photo_evidence),
            ("fraud_signal", is_fraud_signal),
            ("asis_manual_touches", asis_touches),
            ("asis_handle_minutes", f"{asis_handle_min:.1f}"),
            ("asis_refund_cycle_hours", f"{asis_cycle_h:.2f}"),
            ("asis_sla_target_hours", f"{ASSUMPTIONS['asis_sla_hours']:.0f}"),
            ("asis_customer_contacts", asis_contacts),
            ("asis_refund_rework", asis_rework),
            ("tobe_route", route),
            ("tobe_manual_touches", tobe_touches),
            ("tobe_handle_minutes", f"{tobe_handle_min:.1f}"),
            ("tobe_refund_cycle_hours", f"{tobe_cycle_h:.2f}"),
            ("tobe_sla_target_hours", f"{tobe_sla_h:.0f}"),
            ("tobe_customer_contacts", tobe_contacts),
            ("tobe_refund_rework", tobe_rework),
        ]))
    return rows


def write_csv(path, rows, header=None):
    with open(path, "w", newline="", encoding="utf-8") as f:
        if rows and isinstance(rows[0], dict):
            w = csv.DictWriter(f, fieldnames=header or list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        else:
            w = csv.writer(f)
            if header:
                w.writerow(header)
            w.writerows(rows)


# ---------------------------------------------------------------------------
# 2. SQL KPI computation
# ---------------------------------------------------------------------------
def split_queries(sql_text: str):
    """Split the SQL file into named queries using '-- name: <query_name>' markers."""
    queries = OrderedDict()
    current = None
    buf = []
    for line in sql_text.splitlines():
        m = re.match(r"\s*--\s*name:\s*(\w+)", line)
        if m:
            if current:
                queries[current] = "\n".join(buf)
            current, buf = m.group(1), []
        elif current:
            buf.append(line)
    if current:
        queries[current] = "\n".join(buf)
    return queries


def run_sql(rows):
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    cols = list(rows[0].keys())
    numeric = {"item_value_gbp", "asis_handle_minutes", "asis_refund_cycle_hours",
               "asis_sla_target_hours", "tobe_handle_minutes", "tobe_refund_cycle_hours",
               "tobe_sla_target_hours"}
    ints = {"days_since_delivery", "prior_returns_12m", "customer_risk_score", "order_matched",
            "item_condition_ok", "photo_evidence", "fraud_signal", "asis_manual_touches",
            "asis_customer_contacts", "asis_refund_rework", "tobe_manual_touches",
            "tobe_customer_contacts", "tobe_refund_rework"}
    defs = []
    for c in cols:
        t = "REAL" if c in numeric else "INTEGER" if c in ints else "TEXT"
        defs.append(f"{c} {t}")
    con.execute(f"CREATE TABLE returns ({', '.join(defs)})")
    con.executemany(f"INSERT INTO returns VALUES ({', '.join('?' * len(cols))})",
                    [tuple(r[c] for c in cols) for r in rows])
    with open(SQL_FILE, encoding="utf-8") as f:
        queries = split_queries(f.read())
    results = OrderedDict()
    for name, q in queries.items():
        cur = con.execute(q)
        results[name] = [dict(r) for r in cur.fetchall()]
    con.close()
    return results


# ---------------------------------------------------------------------------
# 3. Business case
# ---------------------------------------------------------------------------
def npv(rate, cashflows):
    return sum(cf / ((1 + rate) ** t) for t, cf in enumerate(cashflows))


def irr(cashflows):
    lo, hi = -0.99, 10.0
    if npv(lo, cashflows) < 0 or npv(hi, cashflows) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(mid, cashflows) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def payback_months(investment, annual_net_by_year):
    """Undiscounted payback in months, assuming each year's net benefit accrues evenly."""
    cum = 0.0
    months = 0
    for yearly in annual_net_by_year:
        monthly = yearly / 12
        for _ in range(12):
            if monthly <= 0:
                return None
            if cum + monthly >= investment:
                return months + (investment - cum) / monthly
            cum += monthly
            months += 1
    return None


def business_case(kpis):
    a = ASSUMPTIONS
    scale = a["annual_return_volume"] / kpis["returns"]
    hourly = a["agent_cost_per_hour_gbp"]
    # per-quarter costs from the synthetic sample, scaled to a year
    labour_asis = kpis["asis_handle_minutes"] / 60 * hourly * scale
    labour_tobe = kpis["tobe_handle_minutes"] / 60 * hourly * scale
    contact_asis = kpis["asis_contacts"] * a["contact_cost_gbp"] * scale
    contact_tobe = kpis["tobe_contacts"] * a["contact_cost_gbp"] * scale
    rework_cost_each = 0.5 * hourly  # 30 minutes to correct a refund error
    rework_asis = kpis["asis_rework"] * rework_cost_each * scale
    rework_tobe = kpis["tobe_rework"] * rework_cost_each * scale
    base_saving = (labour_asis - labour_tobe) + (contact_asis - contact_tobe) + (rework_asis - rework_tobe)

    # Share of benefit that scales with auto-approval: the auto-approved share of labour saved.
    auto_labour_share = kpis["auto_share_of_labour_saved"]
    auto_rate = kpis["auto_approval_rate_pct"] / 100

    out = []
    detail = OrderedDict()
    detail["annual_labour_cost_asis"] = labour_asis
    detail["annual_labour_cost_tobe"] = labour_tobe
    detail["annual_contact_cost_asis"] = contact_asis
    detail["annual_contact_cost_tobe"] = contact_tobe
    detail["annual_rework_cost_asis"] = rework_asis
    detail["annual_rework_cost_tobe"] = rework_tobe
    detail["annual_gross_saving_base"] = base_saving

    for name, (realisation, uplift_pp, cost_factor) in SCENARIOS.items():
        new_auto = min(0.95, max(0.0, auto_rate + uplift_pp / 100))
        auto_factor = new_auto / auto_rate if auto_rate else 1.0
        # benefits = auto-driven part x auto_factor + rest, then x realisation
        gross = base_saving * (auto_labour_share * auto_factor + (1 - auto_labour_share)) * realisation
        invest = a["implementation_cost_gbp"] * cost_factor
        run = a["annual_run_cost_gbp"] * cost_factor
        net = [gross * RAMP_YEAR1 - run, gross - run, gross - run]
        cfs = [-invest] + net
        pb = payback_months(invest, net)
        three_yr_net = sum(net) - invest
        roi = three_yr_net / invest
        r = irr(cfs)
        out.append(OrderedDict([
            ("scenario", name),
            ("benefit_realisation_pct", f"{realisation * 100:.0f}"),
            ("auto_approval_rate_pct", f"{new_auto * 100:.1f}"),
            ("implementation_cost_gbp", f"{invest:.0f}"),
            ("annual_run_cost_gbp", f"{run:.0f}"),
            ("annual_gross_benefit_gbp", f"{gross:.0f}"),
            ("year1_net_benefit_gbp", f"{net[0]:.0f}"),
            ("year2_net_benefit_gbp", f"{net[1]:.0f}"),
            ("year3_net_benefit_gbp", f"{net[2]:.0f}"),
            ("three_year_net_benefit_gbp", f"{three_yr_net:.0f}"),
            ("npv_3yr_gbp", f"{npv(a['discount_rate'], cfs):.0f}"),
            ("irr_pct", f"{r * 100:.1f}" if r is not None else "n/a"),
            ("payback_months", f"{pb:.1f}" if pb is not None else ">36"),
            ("roi_3yr_pct", f"{roi * 100:.1f}"),
            ("discount_rate_pct", f"{a['discount_rate'] * 100:.0f}"),
        ]))
    return out, detail


# ---------------------------------------------------------------------------
# 4. RTM validation
# ---------------------------------------------------------------------------
ID_PATTERNS = OrderedDict([
    ("BR", r"\bBR-\d{2}\b"),
    ("FR", r"\bFR-\d{2}\b"),
    ("NFR", r"\bNFR-\d{2}\b"),
    ("US", r"\bUS-\d{2}\b"),
    ("TC", r"\bTC-\d{2}\b"),
    ("KPI", r"\bKPI-\d{2}\b"),
])

DOC_SOURCES = {
    "BR": ["01_BRD_FRD.md"],
    "FR": ["01_BRD_FRD.md"],
    "NFR": ["01_BRD_FRD.md"],
    "US": ["03_User_Stories_and_AC.md"],
    "TC": ["04_UAT_Test_Plan_and_Scripts.md"],
    "KPI": ["05_Power_Automate_and_KPI_Design.md"],
}

RTM_COLUMNS = ["br_id", "fr_id", "user_story_id", "uat_test_case_id", "kpi_id"]


def ids_in_file(path, kind):
    with open(path, encoding="utf-8") as f:
        return set(re.findall(ID_PATTERNS[kind], f.read()))


def split_ids(cell):
    return [x.strip() for x in re.split(r"[;|,]", cell or "") if x.strip()]


def validate_rtm():
    issues = []
    report = OrderedDict()
    defined = {}
    for kind, files in DOC_SOURCES.items():
        s = set()
        for fn in files:
            p = os.path.join(DOCS_DIR, fn)
            if not os.path.exists(p):
                issues.append(f"missing doc {fn}")
                continue
            s |= ids_in_file(p, kind)
        defined[kind] = s

    with open(RTM_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rtm_rows = list(reader)
    for col in RTM_COLUMNS:
        if col not in header:
            issues.append(f"RTM missing column {col}")
    if issues:
        return False, issues, report

    col_kind = {"br_id": "BR", "fr_id": "FR", "user_story_id": "US",
                "uat_test_case_id": "TC", "kpi_id": "KPI"}
    if "nfr_id" in header:
        col_kind["nfr_id"] = "NFR"

    referenced = {k: set() for k in ID_PATTERNS}
    # links between adjacent levels for orphan checks
    links = {("BR", "FR"): set(), ("FR", "US"): set(), ("US", "TC"): set(), ("FR", "KPI"): set()}
    level_of_col = {v: k for k, v in col_kind.items()}

    for n, row in enumerate(rtm_rows, start=2):
        cell_ids = {}
        for col, kind in col_kind.items():
            ids = split_ids(row.get(col, ""))
            if not ids and col in RTM_COLUMNS:
                issues.append(f"RTM row {n}: empty {col}")
            for i in ids:
                if not re.fullmatch(ID_PATTERNS[kind], i):
                    issues.append(f"RTM row {n}: malformed {kind} id '{i}'")
                elif i not in defined[kind]:
                    issues.append(f"RTM row {n}: {i} not found in {', '.join(DOC_SOURCES[kind])}")
                referenced[kind].add(i)
            cell_ids[kind] = ids
        for (a, b) in links:
            for x in cell_ids.get(a, []):
                for y in cell_ids.get(b, []):
                    links[(a, b)].add((x, y))

    # every ID used anywhere in docs/README must be defined in its home doc (catches typos)
    all_md = [os.path.join(ROOT, "README.md")] + [
        os.path.join(DOCS_DIR, f) for f in sorted(os.listdir(DOCS_DIR)) if f.endswith(".md")]
    for p in all_md:
        if not os.path.exists(p):
            continue
        for kind in ID_PATTERNS:
            for i in ids_in_file(p, kind) - defined[kind]:
                issues.append(f"{os.path.relpath(p, ROOT)} references undefined {i}")

    for kind in ["BR", "FR", "US", "TC", "KPI"] + (["NFR"] if "nfr_id" in header else []):
        missing = sorted(defined[kind] - referenced[kind])
        if missing:
            issues.append(f"{kind} defined in docs but absent from RTM (orphan): {', '.join(missing)}")
        report[kind] = (len(defined[kind]), len(defined[kind] & referenced[kind]))

    # forward/backward coverage between levels
    for (a, b), pairs in links.items():
        a_linked = {x for x, _ in pairs}
        b_linked = {y for _, y in pairs}
        for x in sorted(defined[a] - a_linked):
            issues.append(f"{x} has no linked {b} in RTM")
        for y in sorted(defined[b] - b_linked):
            issues.append(f"{y} has no linked {a} in RTM")

    if "nfr_id" in header:
        nfr_linked_fr = set()
        fr_with_nfr = set()
        for row in rtm_rows:
            for nf in split_ids(row.get("nfr_id", "")):
                nfr_linked_fr.add(nf)
        for nf in sorted(defined["NFR"] - nfr_linked_fr):
            issues.append(f"{nf} not linked in RTM")

    report["rtm_rows"] = len(rtm_rows)
    return not issues, issues, report


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def fmt(v):
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def main():
    os.makedirs(ART_DIR, exist_ok=True)
    rows = generate_dataset()
    write_csv(os.path.join(DATA_DIR, "returns_baseline_synthetic.csv"), rows)

    results = run_sql(rows)
    for name, res in results.items():
        if res:
            write_csv(os.path.join(ART_DIR, f"{name}.csv"), res)

    summary = results["kpi_baseline_vs_tobe"][0]
    k = dict(summary)
    # share of labour minutes saved that comes from auto-approved returns
    auto_saved_min = sum(float(r["asis_handle_minutes"]) - float(r["tobe_handle_minutes"])
                         for r in rows if r["tobe_route"] == "Auto-approve")
    total_saved_min = sum(float(r["asis_handle_minutes"]) - float(r["tobe_handle_minutes"]) for r in rows)
    k["auto_share_of_labour_saved"] = auto_saved_min / total_saved_min
    k["asis_contacts"] = sum(int(r["asis_customer_contacts"]) for r in rows)
    k["tobe_contacts"] = sum(int(r["tobe_customer_contacts"]) for r in rows)
    k["asis_rework"] = sum(int(r["asis_refund_rework"]) for r in rows)
    k["tobe_rework"] = sum(int(r["tobe_refund_rework"]) for r in rows)
    k["asis_handle_minutes"] = sum(float(r["asis_handle_minutes"]) for r in rows)
    k["tobe_handle_minutes"] = sum(float(r["tobe_handle_minutes"]) for r in rows)

    bc_rows, detail = business_case(k)
    write_csv(os.path.join(ART_DIR, "business_case_summary.csv"), bc_rows)
    write_csv(os.path.join(ART_DIR, "business_case_cost_buildup.csv"),
              [OrderedDict([("component", kk), ("annual_gbp", f"{vv:.0f}")]) for kk, vv in detail.items()])

    ok, issues, report = validate_rtm()

    # ---------------- console output ----------------
    print("Northstar Retail returns automation - BA pack analysis (SYNTHETIC data)")
    print(f"Generated {len(rows)} synthetic return requests -> data/returns_baseline_synthetic.csv (seed {SEED})\n")
    print("KPI baseline (As-Is) vs simulated To-Be")
    for kk, vv in summary.items():
        print(f"  {kk:38s} {fmt(vv)}")
    for name in results:
        if name == "kpi_baseline_vs_tobe":
            continue
        print(f"\n[{name}]")
        res = results[name]
        if res:
            hdr = list(res[0].keys())
            print("  " + " | ".join(hdr))
            for r in res:
                print("  " + " | ".join(fmt(r[h]) for h in hdr))
    print("\nBusiness case cost build-up (annual, GBP)")
    for kk, vv in detail.items():
        print(f"  {kk:32s} {vv:,.0f}")
    print("\n3-year business case scenarios")
    hdr = list(bc_rows[0].keys())
    print("  " + " | ".join(hdr))
    for r in bc_rows:
        print("  " + " | ".join(r[h] for h in hdr))

    print("\nRTM validation")
    for kind, v in report.items():
        if kind == "rtm_rows":
            print(f"  RTM rows: {v}")
        else:
            print(f"  {kind}: {v[1]}/{v[0]} referenced in RTM")
    if ok:
        print("  RESULT: PASS - 100% forward and backward coverage, zero orphan IDs")
    else:
        print(f"  RESULT: FAIL ({len(issues)} issues)")
        for i in issues:
            print("   - " + i)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
