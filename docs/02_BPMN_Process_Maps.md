# 02 · BPMN-Style Process Maps — As-Is and To-Be

**Project:** Northstar Retail — E-Commerce Returns & Refund Automation
**Notation:** BPMN-style flowcharts drawn in Mermaid. Each swimlane is a Mermaid \`subgraph\`; rounded nodes are events, rectangles are tasks, diamonds are gateways. Diagrams are designed to be re-drawn in a BPMN 2.0 tool (e.g. Camunda Modeler, Visio, Lucidchart) without changing the logic.

> All timings are from the **synthetic** dataset of 5,000 return requests ([\`artifacts/\`](../artifacts/)). Northstar Retail is fictional.

---

## 1. As-Is process — manual returns and refunds

### 1.1 As-Is swimlane flowchart

~~~mermaid
flowchart TD
    subgraph L1["Customer"]
        A1(["Start: customer wants to return item"])
        A2["Email Customer Care or ask in store"]
        A3["Send item by post or drop off in store"]
        A4{"Refund received?"}
        A5["Contact Customer Care to chase refund"]
        A6(["End: refund received"])
    end

    subgraph L2["Customer Care"]
        B1["Log request in shared returns inbox"]
        B2["Reply with returns instructions"]
        B3["Answer status enquiry manually"]
    end

    subgraph L3["Returns Team"]
        C1["Pick request from inbox queue"]
        C2["Match order and check return window"]
        C3{"Order matched and info complete?"}
        C4["Email customer asking for missing information"]
        C5["Wait for customer reply"]
        C6["Inspect item on arrival"]
        C7{"Approve refund?"}
        C8["Record decline and notify customer"]
        C9["Add approved refund to spreadsheet"]
    end

    subgraph L4["Finance"]
        D1["Process refund spreadsheet in daily batch"]
        D2{"Refund correct?"}
        D3["Correct refund manually - rework"]
        D4["Issue refund to original payment method"]
    end

    A1 --> A2 --> B1 --> B2 --> A3 --> C1
    C1 --> C2 --> C3
    C3 -- "No" --> C4 --> C5 --> C2
    C3 -- "Yes" --> C6 --> C7
    C7 -- "No" --> C8 --> A6
    C7 -- "Yes" --> C9 --> D1 --> D2
    D2 -- "No" --> D3 --> D4
    D2 -- "Yes" --> D4 --> A4
    A4 -- "No, still waiting" --> A5 --> B3 --> A4
    A4 -- "Yes" --> A6
~~~

### 1.2 As-Is step-by-step handoff analysis

| Step | Lane | Activity | Handoff to | Observed issue (synthetic baseline) |
|---|---|---|---|---|
| 1 | Customer | Requests return by email or in store | Customer Care | No structured intake; free-text emails |
| 2 | Customer Care | Logs request in shared inbox | Returns Team | Requests wait for manual pick-up; weekend backlog |
| 3 | Returns Team | Matches order, checks window | — | Manual lookup across order systems |
| 4 | Returns Team | Requests missing information | Customer | Unmatched orders average **135.64 h** cycle and **60.32%** SLA breach (189 requests) |
| 5 | Returns Team | Inspects item, decides | Finance | Every request inspected manually, including low-risk ones |
| 6 | Returns Team | Adds approval to refund spreadsheet | Finance | Spreadsheet re-keying; transcription errors |
| 7 | Finance | Daily batch refund | Customer | Batch timing adds 12–36 h (model assumption) |
| 8 | Finance | Corrects refund errors | Customer | **5.36%** of refunds reworked |
| 9 | Customer | Chases refund status | Customer Care | **41.84%** of returns have at least one status contact |

### 1.3 As-Is bottleneck breakdown

| Bottleneck | Where | Synthetic evidence | Root cause |
|---|---|---|---|
| Queue wait before agent pick-up | Shared inbox → Returns Team | Main contributor to **90.57 h** average cycle | No prioritisation, no automation, weekend backlog |
| Missing-information loop | Returns Team ↔ Customer | Unmatched orders **135.64 h**; damage/fault claims without photo **108.95 h** vs standard requests **87.06 h** | Evidence not requested at intake |
| Uniform manual handling | Returns Team | **100%** manual-touch rate; **12,824** touches for 5,000 returns | No risk-based triage |
| Finance batch and rework | Finance | **5.36%** rework | Spreadsheet handoff, manual keying |
| Invisible status | Customer → Customer Care | **41.84%** repeat-contact rate | No status tracking or proactive notifications |
| Reactive SLA management | Management | **19.62%** SLA breach | No SLA timers or escalation |

---

## 2. To-Be process — automated triage, instant refund and exception routing

### 2.1 To-Be swimlane flowchart

~~~mermaid
flowchart TD
    subgraph T1["Customer"]
        S1(["Start: customer opens returns portal"])
        S2["Submit return request with reason and optional photo"]
        S3["Post item or drop off in store"]
        S4["Track status online"]
        S5(["End: refund issued or request declined"])
    end

    subgraph T2["ReturnFlow triage service"]
        V1["Create return record and send confirmation"]
        V2["Validate order, quantity and return window"]
        V3{"Validation passed?"}
        V4["Decline with reason or request missing information"]
        V5{"Fraud signal or high-value repeat returner?"}
        V6{"Low risk, in policy and value within limit?"}
        V7["Route: Auto-approve"]
        V8{"Carrier first scan or store drop-off confirmed?"}
        V9["Trigger instant refund"]
    end

    subgraph T3["Power Automate orchestration"]
        P1["Create manual review task and notify Returns Team"]
        P2["Create fraud task and notify Risk and Fraud"]
        P3{"SLA at 75 percent or breached?"}
        P4["Escalate to team lead"]
        P5["Retry failed integration or send to error queue"]
    end

    subgraph T4["Returns Team - manual review"]
        M1["Review exception in queue"]
        M2{"Decision"}
        M3["Request information from customer"]
    end

    subgraph T5["Risk and Fraud"]
        F1["Investigate flagged return"]
        F2{"Fraud confirmed?"}
    end

    subgraph T6["Payments and Finance"]
        R1["Issue refund to original payment method with idempotency key"]
        R2["Write audit record and update KPI extract"]
    end

    S1 --> S2 --> V1 --> V2 --> V3
    V3 -- "No" --> V4 --> S5
    V3 -- "Yes" --> V5
    V5 -- "Yes" --> P2 --> F1 --> F2
    F2 -- "Yes" --> V4
    F2 -- "No" --> M1
    V5 -- "No" --> V6
    V6 -- "Yes" --> V7 --> S3 --> V8
    V8 -- "Yes" --> V9 --> R1
    V8 -- "No scan within 5 days" --> P1
    V6 -- "No" --> P1 --> M1 --> M2
    M2 -- "Approve" --> S3
    M2 -- "Request information" --> M3 --> M1
    M2 -- "Reject" --> V4
    M1 -.-> P3
    P3 -- "Yes" --> P4
    P3 -- "No" --> M1
    R1 --> R2 --> S4 --> S5
    R1 -. "Failure" .-> P5 -.-> R1
~~~

### 2.2 To-Be routing outcomes (synthetic simulation)

| To-Be route | Returns | Share | Avg refund cycle (To-Be) | Avg refund cycle for same returns (As-Is) | Avg manual touches | SLA breach | Repeat-contact rate |
|---|---|---|---|---|---|---|---|
| Auto-approve | 3,146 | 62.92% | 14.08 h | 86.67 h | 0.00 | 0.51% | 6.74% |
| Manual review | 1,815 | 36.30% | 26.05 h | 97.55 h | 1.23 | 0.72% | 8.76% |
| Fraud escalation | 39 | 0.78% | 56.46 h | 79.28 h | 2.46 | 7.69% | 23.08% |

Source: [\`artifacts/kpi_by_tobe_route.csv\`](../artifacts/kpi_by_tobe_route.csv). SLA targets in To-Be: auto-approve 48 h, manual review 72 h, fraud escalation 120 h.

### 2.3 To-Be handoff analysis

| Step | Lane | Activity | Change vs As-Is | Requirement |
|---|---|---|---|---|
| 1 | Customer | Structured online request | Replaces free-text email; evidence captured at intake | FR-01 |
| 2 | ReturnFlow | Automated validation | Removes manual order lookup | FR-02 |
| 3 | ReturnFlow | Rules-based triage | Low-risk returns bypass agents | FR-03, FR-04 |
| 4 | ReturnFlow | Instant refund on carrier scan / store drop-off | Removes inspection wait and finance batch for auto-approved returns | FR-05, FR-12 |
| 5 | Power Automate | Exception task creation and Teams notification | Replaces shared inbox | FR-08 |
| 6 | Returns Team / Risk & Fraud | Decide exceptions with reason codes | Only 37.08% of returns need a manual touch | FR-06, FR-07, FR-11 |
| 7 | Power Automate | SLA timer and escalation | Proactive instead of complaint-driven | FR-10 |
| 8 | Payments | Idempotent refund | Removes spreadsheet re-keying and duplicate refunds | FR-12, NFR-05 |
| 9 | Customer | Self-service status and milestone emails | Reduces chasing contacts | FR-09, FR-13 |

---

## 3. SLA delta — As-Is vs To-Be

| KPI | As-Is (synthetic baseline) | To-Be (simulated) | Change |
|---|---|---|---|
| Average refund cycle time | 90.57 h | 18.76 h | −71.81 h (−79.3%) |
| Median refund cycle time | 84.72 h | 16.71 h | −68.01 h |
| 90th percentile refund cycle time | 139.85 h | 37.67 h | −102.18 h |
| SLA breach rate | 19.62% (SLA 120 h) | 0.64% (route SLAs 48 / 72 / 120 h) | −18.98 pp |
| Manual-touch rate | 100.00% | 37.08% | −62.92 pp |
| Total manual touches | 12,824 | 2,331 | −10,493 |
| Agent handling hours (quarter) | 1,500.52 h | 241.26 h | −1,259.26 h |
| Repeat-contact rate | 41.84% | 7.60% | −34.24 pp |
| Refund rework rate | 5.36% | 1.42% | −3.94 pp |

### 3.1 SLA delta by channel

| Channel | Returns | As-Is avg cycle | To-Be avg cycle | To-Be auto-approval | As-Is SLA breach | To-Be SLA breach |
|---|---|---|---|---|---|---|
| Online - delivered | 2,777 | 90.45 h | 24.48 h | 61.29% | 19.52% | 0.79% |
| Online - return to store | 1,000 | 89.77 h | 11.39 h | 65.30% | 19.40% | 0.40% |
| Store purchase | 717 | 91.42 h | 11.43 h | 64.71% | 19.11% | 0.42% |
| Marketplace | 506 | 91.55 h | 12.27 h | 64.62% | 21.34% | 0.59% |

Source: [\`artifacts/kpi_by_channel.csv\`](../artifacts/kpi_by_channel.csv). "Online - delivered" returns are slower in To-Be because the instant refund waits for the carrier's first scan, whereas store drop-off is confirmed immediately.

### 3.2 Proposed SLA commitments

| Route / state | As-Is commitment | To-Be commitment | Escalation |
|---|---|---|---|
| All returns | Refund within 5 days (120 h) of receipt | — | None (reactive) |
| Auto-approve | — | Refund within 48 h of carrier first scan / store drop-off | IT alert if refund not issued within 4 h of trigger |
| Manual review | — | Decision and refund within 72 h | Team lead alert at 75% of SLA, escalation on breach |
| Fraud escalation | — | Decision within 120 h | Risk & Fraud manager alert on breach |
