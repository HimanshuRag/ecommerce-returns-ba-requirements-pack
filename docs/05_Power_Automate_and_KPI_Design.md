# 05 · Power Automate Exception-Routing Specification & KPI Design

**Project:** Northstar Retail — E-Commerce Returns & Refund Automation
**Prepared by:** Himanshu Raghav, Business Analyst

> KPI baselines and simulated To-Be values are computed from the **synthetic** dataset by [\`data/generate_and_analyze.py\`](../data/generate_and_analyze.py). Northstar Retail is fictional.

---

## Part A — Power Automate workflow blueprint

### A1. Design principles

- **System of record stays in ReturnFlow.** Power Automate orchestrates tasks, notifications and escalations; it does not decide refunds itself. Triage decisions come from the rules engine (FR-04).
- **Idempotent by design.** Every flow checks for an existing record keyed on \`return_id + event_type\` before creating tasks, sending notifications or issuing refunds (NFR-05).
- **Fail visibly.** Failures are retried, then surfaced in an error queue with an alert (FR-16).
- **Least privilege.** Flows run under service accounts scoped to their connectors; fraud data is only posted to the Risk & Fraud channel (NFR-03).

### A2. Flow inventory

| Flow ID | Flow name | Type | Trigger | Purpose | Requirements |
|---|---|---|---|---|---|
| PA-01 | Exception router | Automated cloud flow | When a triage event is written (Dataverse "When a row is added" or HTTP webhook from ReturnFlow) | Create and assign manual review / fraud tasks and notify the owning team | FR-08 |
| PA-02 | SLA monitor | Scheduled cloud flow | Recurrence every 30 minutes | Warn at 75% of SLA, escalate on breach | FR-10 |
| PA-03 | Customer notifications | Automated cloud flow | When return status changes | Send milestone emails to customers | FR-09 |
| PA-04 | Refund dispatcher | Automated cloud flow | When a refund instruction is created | Call payment API with idempotency key; handle retries | FR-05, FR-12, FR-16 |
| PA-05 | Integration error handler | Automated cloud flow | When a flow run fails / error row created | Retry with back-off, then error queue + IT alert | FR-16 |
| PA-06 | Daily KPI extract | Scheduled cloud flow | Recurrence daily 02:00 | Export one row per return to the reporting store | FR-15 |

### A3. PA-01 Exception router — logic

~~~mermaid
flowchart TD
    S(["Trigger: triage event received"]) --> C1{"Event already processed?"}
    C1 -- "Yes" --> E1(["End: duplicate ignored and logged"])
    C1 -- "No" --> C2{"Triage route?"}
    C2 -- "Auto-approve" --> A1["Record auto-approval and start carrier or drop-off watch"]
    A1 --> E2(["End"])
    C2 -- "Manual review" --> M1["Create task in manual review queue with SLA due = now + 72 h"]
    M1 --> M2["Assign to Returns Team and post Teams notification"]
    M2 --> E3(["End"])
    C2 -- "Fraud escalation" --> F1["Create task in fraud queue with SLA due = now + 120 h and hold refund"]
    F1 --> F2["Post Teams notification to Risk and Fraud channel only"]
    F2 --> E4(["End"])
    C2 -- "Unknown" --> X1["Send to error queue and alert IT support"]
    X1 --> E5(["End"])
~~~

**Condition branches**

| Branch | Condition | Actions |
|---|---|---|
| Duplicate | Row exists in \`ProcessedEvents\` for \`return_id + event_type\` | Terminate as "Succeeded", log duplicate |
| Auto-approve | \`route = 'Auto-approve'\` | Write watch record; no human task |
| Manual review | \`route = 'Manual review'\` | Create task (queue = Manual Review, priority by value and SLA), Teams post to *Returns Team* channel |
| Fraud escalation | \`route = 'Fraud escalation'\` | Create task (queue = Fraud), set refund hold, Teams post to *Risk & Fraud* channel |
| Default | Any other value | Error queue + IT alert |

**Reassignment rule:** if a manual review task is unclaimed 24 h before its SLA due time, PA-02 posts a reminder to the team lead; the lead reassigns manually.

### A4. PA-02 SLA monitor — logic

| Step | Logic |
|---|---|
| 1 | List open tasks (status ≠ Completed) from the task table. |
| 2 | For each task compute \`elapsed_pct = (now − created) / (sla_due − created)\`. |
| 3 | If \`elapsed_pct ≥ 0.75\` and warning not yet sent → notify assigned agent and team lead; set \`warning_sent = yes\`. |
| 4 | If \`now > sla_due\` and escalation not yet sent → Teams + email escalation to team lead (fraud queue: Risk & Fraud manager); set \`sla_breached = yes\`. |
| 5 | Write monitoring result to log for KPI-05. |

Flags \`warning_sent\` and \`escalation_sent\` prevent repeated alerts on every 30-minute run.

### A5. PA-04 Refund dispatcher — idempotency and error handling

| Concern | Specification |
|---|---|
| Idempotency key | \`return_id + refund_sequence\` sent as HTTP header to the payment API; retries reuse the same key |
| Duplicate trigger | Before calling the API, check \`Refunds\` table for a completed refund with the same key; if found, end without calling |
| Retry policy | Exponential back-off: 1 min, 5 min, 15 min, 60 min (4 retries) for timeouts/5xx; no retry for 4xx business errors |
| Retry limit reached | Create error-queue item with return ID, payload reference and error; alert IT support via Teams and email |
| Amount check | Refund amount must equal approved amount; mismatch → error queue, no payment call |
| Destination | Original payment method only; not editable by agents (CO-04) |

### A6. Notifications matrix

| Event | Customer (email) | Staff (Teams / email) | Flow |
|---|---|---|---|
| Request received | Confirmation with return ID | — | PA-03 |
| Auto-approved | Approval + return instructions | — | PA-03 |
| Information required | Request + secure upload link | — | PA-03 |
| Manual review task created | — | Returns Team channel | PA-01 |
| Fraud task created | — | Risk & Fraud channel | PA-01 |
| Declined | Decline + plain-language reason | — | PA-03 |
| Refund issued | Refund confirmation with amount and method | — | PA-03 |
| SLA 75% reached | — | Assigned agent + team lead | PA-02 |
| SLA breached | — | Team lead (Teams + email) | PA-02 |
| Integration failure after retries | — | IT support (Teams + email) | PA-05 |

### A7. Environment and ALM notes

- Separate Dev / Test / UAT / Prod environments; flows deployed via Power Platform solutions.
- Connection references and environment variables for channel IDs, SLA durations and thresholds — no hard-coded values.
- Flow run history retained per platform policy; business audit trail kept in ReturnFlow (FR-14).

---

## Part B — KPI dictionary

**Grain for all KPIs:** one row per return request, aggregated monthly (and weekly during hypercare). **Source:** daily KPI extract (FR-15), queried with [\`sql/kpi_queries.sql\`](../sql/kpi_queries.sql).
**SLA definitions:** As-Is — refund within 120 h. To-Be — auto-approve 48 h, manual review 72 h, fraud escalation 120 h (route-specific target in \`tobe_sla_target_hours\`).

| KPI | Name | Formula | SQL definition (SQLite) | Grain | Owner | Baseline (As-Is) | Target (To-Be simulated) | Alert threshold |
|---|---|---|---|---|---|---|---|---|
| KPI-01 | Average refund cycle time | Sum of (refund issued time − request time) ÷ number of returns, in hours | \`AVG(asis_refund_cycle_hours)\` / \`AVG(tobe_refund_cycle_hours)\` | Return; monthly | Head of Customer Operations | 90.57 h | 18.76 h (target ≤ 24 h) | > 30 h monthly average |
| KPI-02 | Auto-approval rate | Returns routed Auto-approve ÷ all returns × 100 | \`100.0 * SUM(CASE WHEN tobe_route = 'Auto-approve' THEN 1 ELSE 0 END) / COUNT(*)\` | Return; monthly | Head of Customer Operations | 0% (no automation) | 62.92% (target ≥ 60%) | < 50% |
| KPI-03 | Manual-touch rate | Returns with ≥ 1 manual touch ÷ all returns × 100 | \`100.0 * SUM(CASE WHEN tobe_manual_touches > 0 THEN 1 ELSE 0 END) / COUNT(*)\` | Return; monthly | Returns Team Lead | 100.00% | 37.08% (target ≤ 40%) | > 45% |
| KPI-04 | Repeat-contact rate | Returns with ≥ 1 customer status contact ÷ all returns × 100 | \`100.0 * SUM(CASE WHEN tobe_customer_contacts > 0 THEN 1 ELSE 0 END) / COUNT(*)\` | Return; monthly | Customer Care Manager | 41.84% | 7.60% (target ≤ 10%) | > 15% |
| KPI-05 | SLA breach rate | Returns where refund cycle > applicable SLA ÷ all returns × 100 | \`100.0 * SUM(CASE WHEN tobe_refund_cycle_hours > tobe_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*)\` | Return; weekly | Returns Team Lead | 19.62% | 0.64% (target ≤ 2%) | > 3% |
| KPI-06 | Refund rework rate | Returns with a corrected/refund error ÷ all returns × 100 | \`100.0 * SUM(tobe_refund_rework) / COUNT(*)\` | Return; monthly | Finance Controller | 5.36% | 1.42% (target ≤ 2%) | > 3% |
| KPI-07 | Agent handling effort | Sum of agent handling minutes ÷ 60 | \`SUM(tobe_handle_minutes) / 60.0\` | Quarter (5,000 returns) | Returns Team Lead | 1,500.52 h per quarter | 241.26 h per quarter | > 350 h per quarter |
| KPI-08 | Fraud escalation share | Returns routed to Fraud escalation ÷ all returns × 100 | \`100.0 * SUM(CASE WHEN tobe_route = 'Fraud escalation' THEN 1 ELSE 0 END) / COUNT(*)\` | Return; monthly | Risk & Fraud Manager | n/a (no systematic routing) | 0.78% (39 returns) | > 2% or < 0.2% (possible rule misconfiguration) |

### B1. Supporting measures

| Measure | As-Is | To-Be |
|---|---|---|
| Median refund cycle time | 84.72 h | 16.71 h |
| 90th percentile refund cycle time | 139.85 h | 37.67 h |
| Total manual touches (5,000 returns) | 12,824 | 2,331 |

### B2. Reporting cadence

- **Daily (hypercare, first 4 weeks):** KPI-02, KPI-05, error-queue volume.
- **Weekly:** KPI-01 to KPI-06 by route and channel; SLA breaches reviewed in operations stand-up.
- **Monthly:** KPI pack to Head of Customer Operations; benefits tracking against business case scenarios.
- **Quarterly:** Threshold review with Risk & Fraud; business case re-forecast.
