# 04 · UAT Test Plan & Scripts

**Project:** Northstar Retail — E-Commerce Returns & Refund Automation
**Test phase:** User Acceptance Testing (UAT) · **Prepared by:** Himanshu Raghav, Business Analyst

---

## 1. Purpose and scope

UAT confirms that ReturnFlow meets the business requirements in [01_BRD_FRD.md](01_BRD_FRD.md) and the acceptance criteria in [03_User_Stories_and_AC.md](03_User_Stories_and_AC.md), from the point of view of the people who will use it: customers, store colleagues, returns agents, fraud analysts, finance and operations.

**In scope:** online and in-store intake, validation, triage routing, instant refund, manual review and fraud queues, Power Automate routing, notifications, SLA escalation, idempotency, error handling, audit trail, KPI extract, role-based access.
**Out of scope:** performance/load testing and penetration testing (run by IT in non-functional testing), warehouse inspection, exchanges.

System integration testing (SIT) must be complete before UAT starts.

## 2. Entry and exit criteria

**Entry criteria**

- BRD/FRD and user stories baselined and signed off.
- SIT completed with no open Critical or High defects.
- UAT environment deployed with the release candidate build and configured triage thresholds (value cap £150, risk score 55 / 70, 30-day window).
- Test data loaded (synthetic orders, customers with defined risk scores, carrier-scan simulator).
- UAT testers nominated, trained and given access; test scripts reviewed by the Business Analyst.

**Exit criteria**

- 100% of Must-have test cases executed; at least 95% of all test cases executed.
- 100% of Must-have test cases passed; overall pass rate ≥ 95%.
- No open Critical or High defects; Medium defects have an agreed fix date or workaround accepted by the Head of Customer Operations.
- RTM updated with UAT results; UAT summary report signed off by Head of Customer Operations and Sponsor.

## 3. Test environment and roles

| Item | Detail |
|---|---|
| Environment | UAT tenant of Microsoft Power Platform, connected to test instances of the order management system, payment sandbox and carrier-scan simulator |
| Data | Synthetic test data only; no live customer personal data |
| Tools | Test management in Azure DevOps / Jira; defects logged with severity and linked test case |
| Duration | 2 weeks (planned), plus 3 days regression |

| Role | Responsibility in UAT |
|---|---|
| Business Analyst (UAT lead) | Plans UAT, maintains scripts and RTM, triages defects, writes summary report |
| Returns agents (2) | Execute manual review scripts |
| Store colleague (1) | Executes in-store drop-off scripts |
| Fraud analyst (1) | Executes fraud queue scripts |
| Finance user (1) | Executes refund and audit scripts |
| Customer Care agent (1) | Executes notification and status scripts |
| IT / Power Platform Lead | Environment support, defect fixes |
| Head of Customer Operations | Accepts UAT results |

## 4. Defect severity and resolution SLA

| Severity | Definition | Example | Response | Fix target |
|---|---|---|---|---|
| Critical (S1) | Business process blocked or financial error; no workaround | Duplicate refund issued; auto-approved refund never triggered | 2 hours | 1 business day |
| High (S2) | Core function fails, workaround difficult | Fraud-signal return auto-approved | 4 hours | 2 business days |
| Medium (S3) | Function works incorrectly but workaround exists | SLA warning sent late | 1 business day | 5 business days |
| Low (S4) | Cosmetic or minor usability issue | Misaligned label on status page | 2 business days | Next release |

## 5. UAT test scripts

Result values: Pass / Fail / Blocked / Not run. Each test links to requirement and story IDs; the full mapping is in the [RTM](../artifacts/requirements_traceability_matrix.csv).

### TC-01 · Submit a valid online return request
- **Links:** US-01 · FR-01 · BR-05
- **Preconditions:** Customer account with an order delivered 10 days ago.
- **Steps:** 1) Sign in to the returns portal. 2) Select the order and one item. 3) Choose reason "Size / fit" and return method "Post". 4) Submit.
- **Expected result:** Return record created with unique ID; confirmation email received with ID and next steps.
- **Result:** ☐ Pass ☐ Fail

### TC-02 · Submission blocked when reason is missing
- **Links:** US-01 · FR-01 · BR-05
- **Preconditions:** Customer has started a return request.
- **Steps:** 1) Select an item. 2) Leave reason blank. 3) Submit.
- **Expected result:** Request not submitted; message identifies the missing reason field.
- **Result:** ☐ Pass ☐ Fail

### TC-03 · In-store drop-off logged against an existing request
- **Links:** US-02 · FR-01, FR-05 · BR-01, BR-05
- **Preconditions:** Auto-approved return "RMA-00002" created online; store colleague signed in.
- **Steps:** 1) Enter "RMA-00002" in the store returns screen. 2) Confirm item received.
- **Expected result:** Status changes to "Received at store" with timestamp; drop-off confirmation triggers the refund flow.
- **Result:** ☐ Pass ☐ Fail

### TC-04 · Eligible return passes validation
- **Links:** US-03 · FR-02 · BR-02
- **Preconditions:** Request for item delivered 12 days ago, not previously returned.
- **Steps:** 1) Submit the request. 2) Open the return record as returns team lead.
- **Expected result:** Validation result "Passed"; request proceeds to triage.
- **Result:** ☐ Pass ☐ Fail

### TC-05 · Change-of-mind return outside the window is declined
- **Links:** US-03, US-04 · FR-02, FR-09 · BR-02, BR-05
- **Preconditions:** Order delivered 45 days ago.
- **Steps:** 1) Submit return with reason "Changed mind". 2) Check customer email and status page.
- **Expected result:** Request declined with reason "Outside return window"; customer emailed; status shows "Declined" with the reason.
- **Result:** ☐ Pass ☐ Fail

### TC-06 · Unmatched order placed on hold and information requested
- **Links:** US-03, US-04 · FR-02, FR-09 · BR-02, BR-05
- **Preconditions:** Request with an order reference that does not match the customer.
- **Steps:** 1) Submit the request. 2) Check return status. 3) Check customer email.
- **Expected result:** Status "On hold - information required"; email with secure upload link sent.
- **Result:** ☐ Pass ☐ Fail

### TC-07 · Low-risk return is auto-approved
- **Links:** US-05 · FR-04 · BR-01, BR-02
- **Preconditions:** Validated return £45, delivered 10 days ago, risk score 20, 1 prior return, condition acceptable.
- **Steps:** 1) Submit the request. 2) Open the return record.
- **Expected result:** Route "Auto-approve"; determining rules recorded.
- **Result:** ☐ Pass ☐ Fail

### TC-08 · Boundary and above-limit values routed correctly
- **Links:** US-05 · FR-04 · BR-02
- **Preconditions:** Two validated returns meeting all other auto-approval conditions: A = £150.00, B = £180.00.
- **Steps:** 1) Submit A. 2) Submit B. 3) Check routes.
- **Expected result:** A routed "Auto-approve"; B routed "Manual review".
- **Result:** ☐ Pass ☐ Fail

### TC-09 · Instant refund on carrier first scan, duplicate scan ignored
- **Links:** US-06 · FR-05, FR-12 · BR-01, BR-06
- **Preconditions:** Auto-approved posted return; carrier-scan simulator available.
- **Steps:** 1) Send first scan event. 2) Check refund and customer email. 3) Send the same scan event again. 4) Check refunds.
- **Expected result:** One refund issued to original payment method after first scan; "refund issued" email sent; second event creates no additional refund.
- **Result:** ☐ Pass ☐ Fail

### TC-10 · No carrier scan within 5 days routes to manual review
- **Links:** US-06 · FR-05, FR-06 · BR-01, BR-03
- **Preconditions:** Auto-approved posted return, label created, no scan events.
- **Steps:** 1) Advance simulated time by 5 days. 2) Check route and notifications.
- **Expected result:** Return routed to manual review; Returns Team notified.
- **Result:** ☐ Pass ☐ Fail

### TC-11 · Threshold change is controlled and versioned
- **Links:** US-07 · FR-04, FR-14 · BR-02, BR-06
- **Preconditions:** Head of Customer Operations and returns agent accounts.
- **Steps:** 1) As Head of Customer Operations change value cap from £150 to £120. 2) Submit a £130 low-risk return. 3) Open audit log. 4) As returns agent open threshold settings.
- **Expected result:** £130 return routed "Manual review"; change logged with user, timestamp, old/new values and new rule version; agent cannot edit settings.
- **Result:** ☐ Pass ☐ Fail

### TC-12 · Manual review decision requires a reason code
- **Links:** US-08 · FR-06, FR-11 · BR-03, BR-06
- **Preconditions:** Returns agent signed in; manual review task open.
- **Steps:** 1) Open manual review queue and check ordering. 2) Choose "Reject" without reason code and save. 3) Select a reason code and save.
- **Expected result:** Queue ordered by SLA due time with countdown; save without reason code blocked; with reason code decision saved with user and timestamp; customer notified.
- **Result:** ☐ Pass ☐ Fail

### TC-13 · Power Automate routes exception tasks without duplicates
- **Links:** US-09 · FR-08 · BR-03
- **Preconditions:** Routing flow enabled; Teams channels configured.
- **Steps:** 1) Submit a return that triages to "Manual review". 2) Check task and Teams channel. 3) Re-send the same triage event. 4) Submit a return that triages to "Fraud escalation". 5) Check fraud queue and channels.
- **Expected result:** One manual review task created and Returns Team channel notified; re-sent event creates no second task; fraud task created in fraud queue and only Risk & Fraud channel notified.
- **Result:** ☐ Pass ☐ Fail

### TC-14 · SLA warning and breach escalation
- **Links:** US-10 · FR-10 · BR-03
- **Preconditions:** Manual review task with 72-hour SLA; SLA monitor running on simulated clock.
- **Steps:** 1) Advance clock to 54 hours with task open. 2) Check notifications. 3) Advance clock past 72 hours. 4) Check escalation and queue flag. 5) Complete another task before its SLA and run monitor.
- **Expected result:** Warning at 54 hours to agent and team lead; escalation to team lead in Teams and email after 72 hours; task flagged "SLA breached"; no alerts for the completed task.
- **Result:** ☐ Pass ☐ Fail

### TC-15 · Integration failure retried and sent to error queue
- **Links:** US-11 · FR-16 · BR-03
- **Preconditions:** Payment sandbox can be set to time out.
- **Steps:** 1) Trigger a refund while payment sandbox times out once. 2) Check retries and refund count. 3) Set sandbox to fail always and trigger another refund. 4) Check error queue and IT alert.
- **Expected result:** Retry with same idempotency key succeeds and refund issued once; after retry limit the item is in the error queue and IT support alerted with return ID and error.
- **Result:** ☐ Pass ☐ Fail

### TC-16 · Fraud-signal return escalated and held
- **Links:** US-12 · FR-03, FR-07 · BR-04
- **Preconditions:** Customer with risk score 75; customer with 6 returns in 12 months.
- **Steps:** 1) Submit return for risk-score-75 customer. 2) Submit £450 return for the frequent returner. 3) Check routes and refund status.
- **Expected result:** Both routed "Fraud escalation"; tasks in fraud queue; refunds held pending fraud decision.
- **Result:** ☐ Pass ☐ Fail

### TC-17 · Fraud decision outcomes
- **Links:** US-12 · FR-07, FR-11 · BR-04, BR-06
- **Preconditions:** Two fraud-queue tasks; fraud analyst signed in.
- **Steps:** 1) Record "Fraud not confirmed" on task 1. 2) Record "Fraud confirmed" with reason code on task 2. 3) Check routing and customer notifications.
- **Expected result:** Task 1 moves to manual review; task 2 refund declined and customer notified without disclosing fraud scoring.
- **Result:** ☐ Pass ☐ Fail

### TC-18 · Refund accuracy, partial approval and duplicate prevention
- **Links:** US-13 · FR-12 · BR-06
- **Preconditions:** Approved card-paid return; partially approved return (£60 of £90); completed refund "RMA-00456".
- **Steps:** 1) Issue refund for the card-paid return. 2) Issue refund for the partially approved return. 3) Re-send refund instruction for "RMA-00456" with the same idempotency key.
- **Expected result:** Refund to original card for approved amount; partial refund £60; original result returned for "RMA-00456" and no second refund.
- **Result:** ☐ Pass ☐ Fail

### TC-19 · Audit trail completeness and protection
- **Links:** US-13 · FR-14 · BR-06
- **Preconditions:** Return fully processed; auditor and agent accounts.
- **Steps:** 1) Open the audit log as auditor. 2) As returns agent attempt to edit or delete an audit entry.
- **Expected result:** Log shows validation, route, rule version, decision, user, timestamps, refund instruction and notifications; edit/delete not permitted.
- **Result:** ☐ Pass ☐ Fail

### TC-20 · Status tracking, notifications and daily KPI extract
- **Links:** US-14 · FR-09, FR-13, FR-15 · BR-05, BR-07
- **Preconditions:** Approved return in transit; status link; daily extract job scheduled.
- **Steps:** 1) Open status link. 2) Progress return to refund issued and check emails. 3) Open status link with invalid token. 4) Run daily extract job for previous day.
- **Expected result:** Status "In transit" with expected refund trigger; emails for approved and refund issued; invalid token shows no details and asks to sign in; extract produced with one row per return including timestamps, route, touches, contacts, SLA outcome and rework flag.
- **Result:** ☐ Pass ☐ Fail

## 6. Test execution summary template

| Metric | Count |
|---|---|
| Test cases planned | 20 |
| Executed | |
| Passed | |
| Failed | |
| Blocked | |
| Open defects by severity (S1/S2/S3/S4) | |

## 7. UAT sign-off

| Role | Name | Decision | Date |
|---|---|---|---|
| Head of Customer Operations | | | |
| Project sponsor (COO) | | | |
| Business Analyst (UAT lead) | Himanshu Raghav | | |
