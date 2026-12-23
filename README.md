# E-Commerce Returns & Refund Automation — End-to-End Business Analysis Pack

**Author:** Himanshu Raghav · [GitHub: HimanshuRag](https://github.com/HimanshuRag)
**Type:** Business Analyst portfolio case study — requirements engineering, process mapping, UAT, KPI design and business case
**Company scenario:** *Northstar Retail* (fictional), a mid-sized omnichannel retailer

> **Data transparency.** Northstar Retail and the operational dataset used for the baseline/target SLA simulation are **synthetic**. The dataset of 5,000 return requests is generated deterministically by [\`data/generate_and_analyze.py\`](data/generate_and_analyze.py) (fixed seed 20261223). Every operational number in this repository is a synthetic baseline or modelled target, not measured company data. Public industry statistics are cited only where verified, in [Industry context](#industry-context-verified-public-sources).

---

## Executive overview

Northstar Retail accepts returns from its website, app, marketplaces and stores. Today every return is logged, checked and refunded **manually**, which makes refunds slow, consumes agent time on routine cases and generates "where is my refund" contacts.

This pack specifies **ReturnFlow**, a target solution that:

1. validates return eligibility automatically,
2. **auto-approves** low-risk, policy-compliant returns and issues an **instant refund** on the carrier's first scan or store drop-off,
3. routes exceptions to a **manual review** queue and suspected fraud to a **fraud escalation** queue through **Power Automate**, with SLA timers and escalation,
4. keeps customers informed and gives operations a daily KPI extract.

It contains the artefacts a Business Analyst produces from discovery to UAT sign-off, plus a reproducible Python/SQL analysis that quantifies the baseline, simulates the target state, models ROI and checks that the requirements traceability matrix has full coverage.

## Problem statement

From the synthetic baseline of 5,000 return requests (one quarter):

| Problem | Synthetic baseline |
|---|---|
| Slow refunds | Average refund cycle **90.57 h**; 90th percentile **139.85 h** |
| Routine returns handled manually | **100%** of returns manually touched; **12,824** manual touches |
| Customers chasing refunds | **41.84%** of returns have at least one status contact |
| Missed SLA | **19.62%** of returns breach the 5-day (120 h) refund SLA |
| Refund errors | **5.36%** of refunds need rework |
| Stalled exceptions | Unmatched orders average **135.64 h** and **60.32%** SLA breach |

## Deliverables

| # | Deliverable | BA skill demonstrated | File |
|---|---|---|---|
| 1 | Business Requirements Document & Functional Requirements Specification (BR-01–BR-08, FR-01–FR-16, NFR-01–NFR-06, RACI, RAID) | Requirements elicitation & documentation | [docs/01_BRD_FRD.md](docs/01_BRD_FRD.md) |
| 2 | As-Is & To-Be BPMN-style process maps, handoff analysis, bottleneck breakdown, SLA delta | Process mapping & analysis | [docs/02_BPMN_Process_Maps.md](docs/02_BPMN_Process_Maps.md) |
| 3 | 14 INVEST user stories in 5 epics with Gherkin acceptance criteria, MoSCoW and story points | Agile requirements | [docs/03_User_Stories_and_AC.md](docs/03_User_Stories_and_AC.md) |
| 4 | UAT plan, entry/exit criteria, defect severity matrix and 20 test scripts | UAT management | [docs/04_UAT_Test_Plan_and_Scripts.md](docs/04_UAT_Test_Plan_and_Scripts.md) |
| 5 | Power Automate exception-routing blueprint and KPI dictionary (KPI-01–KPI-08) | Solution specification & KPI design | [docs/05_Power_Automate_and_KPI_Design.md](docs/05_Power_Automate_and_KPI_Design.md) |
| 6 | Requirements Traceability Matrix (BR → FR → US → TC → KPI, plus NFR and Power Automate flow) | Traceability | [artifacts/requirements_traceability_matrix.csv](artifacts/requirements_traceability_matrix.csv) |
| 7 | Synthetic dataset, SQL KPI queries, ROI/NPV/payback model and RTM validator | Quantitative analysis | [data/](data/), [sql/kpi_queries.sql](sql/kpi_queries.sql) |

## Key results (synthetic simulation)

| KPI | As-Is baseline | To-Be simulated | Target |
|---|---|---|---|
| KPI-01 Average refund cycle time | 90.57 h | 18.76 h | ≤ 24 h |
| KPI-02 Auto-approval rate | 0% | 62.92% | ≥ 60% |
| KPI-03 Manual-touch rate | 100.00% | 37.08% | ≤ 40% |
| KPI-04 Repeat-contact rate | 41.84% | 7.60% | ≤ 10% |
| KPI-05 SLA breach rate | 19.62% | 0.64% | ≤ 2% |
| KPI-06 Refund rework rate | 5.36% | 1.42% | ≤ 2% |
| KPI-07 Agent handling hours (quarter) | 1,500.52 h | 241.26 h | — |

To-Be routing mix: Auto-approve **3,146 (62.92%)**, Manual review **1,815 (36.30%)**, Fraud escalation **39 (0.78%)**.

## Business case (synthetic model)

Annual cost build-up, scaling the quarterly sample to 20,000 returns per year (GBP, synthetic assumptions: agent cost £18/hour, £4.50 per customer contact, 30 minutes to correct a refund error):

| Component | As-Is annual | To-Be annual | Annual saving |
|---|---|---|---|
| Agent handling labour | £108,038 | £17,371 | £90,667 |
| Customer status contacts | £45,234 | £7,020 | £38,214 |
| Refund rework | £9,648 | £2,556 | £7,092 |
| **Total** | **£162,920** | **£26,947** | **£135,973** |

Investment assumptions: one-off implementation **£145,000**, annual run cost **£22,000**, discount rate **10%**, year-1 benefit realisation **85%** (phased roll-out/hypercare).

| Scenario | Benefit realisation | Auto-approval rate | Implementation cost | Annual gross benefit | 3-year NPV | IRR | Payback | 3-year ROI |
|---|---|---|---|---|---|---|---|---|
| Conservative | 75% | 52.9% | £166,750 | £90,084 | −£17,926 | 4.0% | 33.4 months | 8.4% |
| Base | 100% | 62.9% | £145,000 | £135,973 | £119,891 | 51.0% | 17.4 months | 121.7% |
| Optimistic | 115% | 67.9% | £145,000 | £165,488 | £189,267 | 72.5% | 14.2 months | 179.8% |

**Interpretation:** the base case pays back in 17.4 months with a positive NPV. The conservative case (lower benefits, 15% cost overrun) has a negative 3-year NPV, so the recommendation is to proceed with stage-gated investment and track auto-approval rate and manual-touch rate monthly during hypercare (risk R-04 in the BRD). Benefits exclude any customer-retention uplift, which keeps the case conservative.

Source: [\`artifacts/business_case_summary.csv\`](artifacts/business_case_summary.csv), [\`artifacts/business_case_cost_buildup.csv\`](artifacts/business_case_cost_buildup.csv).

## Industry context (verified public sources)

These figures describe the wider retail market, **not** Northstar Retail:

- NRF and Happy Returns, [*2025 Retail Returns Landscape*](https://nrf.com/research/2025-retail-returns-landscape) (15 October 2025): total retail returns projected at **$849.9 billion** in 2025; an estimated **19.3% of online sales** returned; **9%** of all returns fraudulent.
- NRF and Happy Returns, [*2024 retail returns to total $890 billion*](https://nrf.com/media-center/press-releases/nrf-and-happy-returns-report-2024-retail-returns-total-890-billion) (5 December 2024): retailers estimated **16.9%** of 2024 annual sales would be returned.

## Repository structure

~~~text
ecommerce-returns-ba-requirements-pack/
├── README.md
├── LICENSE
├── .gitignore
├── docs/
│   ├── 01_BRD_FRD.md
│   ├── 02_BPMN_Process_Maps.md
│   ├── 03_User_Stories_and_AC.md
│   ├── 04_UAT_Test_Plan_and_Scripts.md
│   └── 05_Power_Automate_and_KPI_Design.md
├── artifacts/
│   ├── requirements_traceability_matrix.csv
│   ├── business_case_summary.csv
│   ├── business_case_cost_buildup.csv
│   ├── kpi_baseline_vs_tobe.csv
│   ├── kpi_by_tobe_route.csv
│   ├── kpi_by_channel.csv
│   ├── kpi_weekly_trend.csv
│   └── kpi_asis_bottleneck_drivers.csv
├── data/
│   ├── generate_and_analyze.py
│   └── returns_baseline_synthetic.csv
└── sql/
    └── kpi_queries.sql
~~~

## How to run

Requires Python 3.9+ only (standard library and \`sqlite3\`). From the repository root:

~~~bash
python3 data/generate_and_analyze.py
~~~

The script:

1. regenerates \`data/returns_baseline_synthetic.csv\` (5,000 synthetic return requests, As-Is and simulated To-Be columns),
2. loads it into an in-memory SQLite database and runs each named query in \`sql/kpi_queries.sql\`, writing results to \`artifacts/kpi_*.csv\`,
3. runs the 3-year ROI / NPV / IRR / payback model and writes \`artifacts/business_case_summary.csv\` and \`artifacts/business_case_cost_buildup.csv\`,
4. validates \`artifacts/requirements_traceability_matrix.csv\` against the markdown docs: every BR, FR, NFR, US, TC and KPI ID in the RTM must exist in its source document, every ID defined in the docs must appear in the RTM, and each BR↔FR, FR↔US, US↔TC and FR↔KPI link must give full forward and backward coverage,
5. exits with code **0** only if validation passes, and turns Python warnings into errors.

## Simulation method (summary)

- **As-Is:** every request is queued, checked manually by an agent, inspected, and refunded in a finance batch; weekend arrivals, unmatched orders, missing evidence and refund rework add delay.
- **To-Be:** the triage rules in [BRD section B2](docs/01_BRD_FRD.md#b2-triage-decision-rules-business-rules-for-fr-03-and-fr-04) assign Auto-approve, Manual review or Fraud escalation; cycle times, touches and contacts are drawn from route-specific synthetic distributions.
- The To-Be figures are a **simulation of the proposed design**, not results from a live system; they should be validated in a pilot.

## Licence

[MIT](LICENSE) © 2026 Himanshu Raghav
