# 03 · User Stories & Acceptance Criteria

**Project:** Northstar Retail — E-Commerce Returns & Refund Automation
**Backlog:** 14 user stories across 5 epics · Estimated in story points (Fibonacci) · Prioritised with MoSCoW

Stories follow the INVEST criteria (Independent, Negotiable, Valuable, Estimable, Small, Testable). Acceptance criteria are written in Gherkin (Given/When/Then) and include negative and edge cases. Traceability to requirements and UAT tests is in the [RTM](../artifacts/requirements_traceability_matrix.csv).

## Backlog summary

| Story | Epic | Title | Persona | MoSCoW | Points |
|---|---|---|---|---|---|
| US-01 | E1 Return intake & eligibility | Submit a return request online | Online customer | Must | 5 |
| US-02 | E1 Return intake & eligibility | Log an in-store drop-off | Store colleague | Must | 3 |
| US-03 | E1 Return intake & eligibility | Automatic eligibility validation | Returns team lead | Must | 5 |
| US-04 | E1 Return intake & eligibility | Clear decline or missing-information outcome | Online customer | Should | 3 |
| US-05 | E2 Automated triage & instant refund | Auto-approve low-risk returns | Head of Customer Operations | Must | 8 |
| US-06 | E2 Automated triage & instant refund | Instant refund on carrier scan or store drop-off | Online customer | Must | 5 |
| US-07 | E2 Automated triage & instant refund | Configurable triage thresholds | Head of Customer Operations | Should | 3 |
| US-08 | E3 Exception routing & SLA management | Manual review queue | Returns agent | Must | 5 |
| US-09 | E3 Exception routing & SLA management | Automatic exception task routing | Returns team lead | Must | 5 |
| US-10 | E3 Exception routing & SLA management | SLA breach escalation | Returns team lead | Must | 3 |
| US-11 | E3 Exception routing & SLA management | Resilient handling of integration failures | IT support analyst | Must | 5 |
| US-12 | E4 Fraud, refund accuracy & audit | Fraud escalation queue | Fraud analyst | Must | 5 |
| US-13 | E4 Fraud, refund accuracy & audit | Accurate, non-duplicated refunds with audit trail | Finance controller | Must | 8 |
| US-14 | E5 Customer communication & performance insight | Status tracking, notifications and KPI reporting | Customer Care manager | Should | 5 |

**Total:** 68 story points.

---

## Epic E1 — Return intake & eligibility

### US-01 · Submit a return request online
**As an** online customer, **I want** to submit a return request in the returns portal with my order details, reason and optional photo, **so that** my return is registered immediately without emailing Customer Care.
**Business value:** Structured intake removes manual logging and the missing-information loop (pain points P1, P4). **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-01, BR-05

~~~gherkin
Scenario: Successful online return request
  Given I am signed in and have an order delivered 10 days ago
  When I select an item, choose the reason "Size / fit", choose "Post" as the return method and submit
  Then a return record is created with a unique return ID
  And I receive a confirmation email with the return ID and next steps

Scenario: Mandatory fields missing
  Given I have started a return request
  When I submit without selecting a return reason
  Then the request is not submitted
  And I see a message telling me which field is required

Scenario: Photo evidence requested for damage claims
  Given I choose the reason "Damaged on arrival"
  When I reach the evidence step
  Then I am prompted to upload a photo
  And I can continue without a photo, in which case the request is marked for manual review

Scenario: Duplicate submission
  Given I have already submitted a return for item A on order 1001
  When I submit the same item on order 1001 again
  Then no second return record is created
  And I am shown the existing return ID and its status
~~~

### US-02 · Log an in-store drop-off
**As a** store colleague, **I want** to log a customer's return drop-off against their return request or order, **so that** the drop-off is confirmed instantly and the refund can be triggered.
**Business value:** Store drop-offs get immediate confirmation, shortening cycle time (To-Be average 11.39 h for online-to-store returns). **MoSCoW:** Must · **Points:** 3 · **Requirements:** FR-01, BR-01

~~~gherkin
Scenario: Drop-off against an existing online return request
  Given a customer brings an item with return ID "RMA-00002"
  When I scan or enter the return ID and confirm the item received
  Then the return status changes to "Received at store" with a timestamp
  And the drop-off confirmation event is sent to the triage service

Scenario: Walk-in return without a prior online request
  Given a customer brings an item with a receipt but no return request
  When I look up the order and create the return in store
  Then a return record is created with channel "Online - return to store" or "Store purchase"
  And it is validated and triaged using the same rules as online requests

Scenario: Return ID not recognised
  Given I enter a return ID that does not exist
  When I confirm
  Then I see "Return not found" and can search by order number or customer email instead
~~~

### US-03 · Automatic eligibility validation
**As a** returns team lead, **I want** every request checked automatically against the order, quantity and return window, **so that** agents only review requests that genuinely need judgement.
**Business value:** Removes manual order lookup. **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-02, BR-02

~~~gherkin
Scenario: Eligible request within the window
  Given a request for an item delivered 12 days ago that has not been returned before
  When validation runs
  Then the request passes validation and proceeds to triage

Scenario: Outside the 30-day window for a change-of-mind return
  Given a request with reason "Changed mind" for an item delivered 45 days ago
  When validation runs
  Then the request is declined with reason "Outside return window"

Scenario: Outside the window but exempt reason
  Given a request with reason "Faulty" for an item delivered 45 days ago
  When validation runs
  Then the request is not declined automatically
  And it proceeds to triage, where it cannot be auto-approved without photo evidence

Scenario: Order cannot be matched
  Given a request whose order reference does not match any order for the customer
  When validation runs
  Then the request is placed on hold
  And an information request is sent to the customer

Scenario: Quantity already returned
  Given an order line with quantity 2 of which 2 have already been returned
  When a new return for that line is submitted
  Then the request is declined with reason "Item already returned"
~~~

### US-04 · Clear decline or missing-information outcome
**As an** online customer, **I want** to be told clearly if my return is declined or if more information is needed, **so that** I know what to do next without contacting Customer Care.
**Business value:** Reduces repeat contacts. **MoSCoW:** Should · **Points:** 3 · **Requirements:** FR-02, FR-09, BR-05

~~~gherkin
Scenario: Decline with reason
  Given my return was declined because it is outside the return window
  When the decision is recorded
  Then I receive an email stating the decline and the reason in plain language
  And the status page shows "Declined" with the same reason

Scenario: Missing information requested
  Given my return is on hold because the order could not be matched
  When the hold is applied
  Then I receive an email asking for the order number or proof of purchase with a secure upload link

Scenario: Customer does not respond to information request
  Given I was asked for more information
  When 7 days pass without a response
  Then I receive one reminder
  And after a further 7 days the request is closed as "No response" and I am notified
~~~

---

## Epic E2 — Automated triage & instant refund

### US-05 · Auto-approve low-risk returns
**As** Head of Customer Operations, **I want** low-risk, policy-compliant returns to be approved automatically, **so that** most customers get a fast decision and agents focus on exceptions.
**Business value:** Target auto-approval ≥ 60% (simulated 62.92%). **MoSCoW:** Must · **Points:** 8 · **Requirements:** FR-04, BR-01, BR-02, BR-08

~~~gherkin
Scenario: Low-risk return auto-approved
  Given a validated return worth £45, delivered 10 days ago, risk score 20, 1 prior return in 12 months, item condition acceptable
  When triage runs
  Then the route is "Auto-approve"
  And the rules that determined the route are recorded

Scenario: Value above auto-approval limit
  Given a validated return worth £180 that meets all other auto-approval conditions
  When triage runs
  Then the route is "Manual review"

Scenario: Boundary value at the limit
  Given a validated return worth exactly £150 that meets all other auto-approval conditions
  When triage runs
  Then the route is "Auto-approve"

Scenario: Damage claim without photo
  Given a validated return with reason "Damaged on arrival" and no photo uploaded
  When triage runs
  Then the route is "Manual review"
~~~

### US-06 · Instant refund on carrier scan or store drop-off
**As an** online customer with an auto-approved return, **I want** my refund to be issued as soon as the carrier scans my parcel or the store confirms my drop-off, **so that** I do not wait days for an inspection.
**Business value:** Main driver of cycle-time reduction (KPI-01). **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-05, FR-12, BR-01

~~~gherkin
Scenario: Refund on carrier first scan
  Given my return is auto-approved and I posted the parcel
  When the carrier sends the first scan event for my return label
  Then a refund instruction is sent to the payment service for the approved amount
  And I receive a "refund issued" email

Scenario: Refund on store drop-off
  Given my return is auto-approved and I dropped the item in store
  When the store colleague confirms receipt
  Then the refund instruction is sent immediately

Scenario: No carrier scan received
  Given my return is auto-approved and a label was created
  When 5 days pass with no carrier scan
  Then the return is routed to manual review
  And the returns team is notified

Scenario: Carrier sends the same scan event twice
  Given the refund was already issued on the first scan event
  When the carrier sends the same scan event again
  Then no additional refund is issued
~~~

### US-07 · Configurable triage thresholds
**As** Head of Customer Operations, **I want** triage thresholds (value cap, risk score cut-offs, window) to be configurable without a code release, **so that** we can tune automation safely after launch.
**Business value:** Mitigates risk R-01 and the Conservative scenario. **MoSCoW:** Should · **Points:** 3 · **Requirements:** FR-04, FR-14, BR-02

~~~gherkin
Scenario: Authorised threshold change
  Given I am signed in as Head of Customer Operations
  When I change the auto-approval value cap from £150 to £120 and confirm
  Then new requests are triaged with the £120 cap
  And the change is recorded with my user ID, timestamp, old and new values and a new rule version

Scenario: Unauthorised user attempts change
  Given I am signed in as a returns agent
  When I open the threshold settings
  Then the settings are read-only or not visible

Scenario: Invalid threshold value
  Given I enter a negative value cap
  When I save
  Then the change is rejected with a validation message
~~~

---

## Epic E3 — Exception routing & SLA management

### US-08 · Manual review queue
**As a** returns agent, **I want** a queue of exceptions showing request details, validation results, evidence and SLA countdown, **so that** I can make decisions quickly and in priority order.
**Business value:** Faster exception handling. **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-06, FR-11, BR-03

~~~gherkin
Scenario: Queue ordered by SLA
  Given there are manual review tasks with different SLA due times
  When I open the manual review queue
  Then tasks are ordered by SLA due time, earliest first
  And each task shows the SLA countdown

Scenario: Record a decision with reason code
  Given I am reviewing a task
  When I choose "Reject" and select a reason code
  Then the decision is saved with my user ID and timestamp
  And the customer is notified

Scenario: Decision without reason code
  Given I am reviewing a task
  When I choose "Reject" without selecting a reason code
  Then the decision is not saved and I am asked to select a reason code

Scenario: Two agents open the same task
  Given another agent has already claimed a task
  When I try to claim the same task
  Then I am told it is being handled by the other agent
~~~

### US-09 · Automatic exception task routing
**As a** returns team lead, **I want** Power Automate to create and assign a task for every manual review or fraud escalation, **so that** no exception is lost in a shared inbox.
**Business value:** Replaces the shared inbox (bottleneck). **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-08, BR-03

~~~gherkin
Scenario: Manual review task routed
  Given a request is triaged as "Manual review"
  When the routing flow runs
  Then a task is created in the manual review queue
  And a Microsoft Teams notification is posted to the Returns Team channel with the return ID and SLA due time

Scenario: Fraud task routed
  Given a request is triaged as "Fraud escalation"
  When the routing flow runs
  Then a task is created in the fraud queue
  And only the Risk and Fraud channel is notified

Scenario: Duplicate routing event
  Given a task already exists for return "RMA-00123"
  When the routing flow receives the same triage event again
  Then no second task is created
~~~

### US-10 · SLA breach escalation
**As a** returns team lead, **I want** to be alerted when an exception task is close to or past its SLA, **so that** I can act before the customer is affected.
**Business value:** SLA breach target ≤ 2% (simulated 0.64%). **MoSCoW:** Must · **Points:** 3 · **Requirements:** FR-10, BR-03

~~~gherkin
Scenario: Warning at 75 percent of SLA
  Given a manual review task with a 72-hour SLA
  When 54 hours have passed and the task is still open
  Then the assigned agent and team lead receive a warning notification

Scenario: Escalation on breach
  Given a manual review task has passed its 72-hour SLA
  When the SLA monitor runs
  Then the team lead receives an escalation in Teams and by email
  And the task is flagged "SLA breached" in the queue

Scenario: Completed task not escalated
  Given a task was completed before its SLA
  When the SLA monitor runs
  Then no warning or escalation is sent for that task
~~~

### US-11 · Resilient handling of integration failures
**As an** IT support analyst, **I want** failed calls to the order, carrier or payment systems to be retried and, if still failing, placed in an error queue with an alert, **so that** returns are not lost or refunded twice.
**Business value:** Reliability. **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-16, BR-03

~~~gherkin
Scenario: Transient failure recovered by retry
  Given the payment service returns a timeout for a refund instruction
  When the retry policy runs
  Then the instruction is retried with back-off using the same idempotency key
  And when a retry succeeds the refund is issued once

Scenario: Retry limit reached
  Given the payment service fails on every retry
  When the retry limit is reached
  Then the item is placed in the error queue
  And IT support receives an alert with the return ID and error details

Scenario: Order API unavailable at validation
  Given the order API is unavailable when a request is submitted
  When validation cannot run
  Then the request is saved with status "Pending validation"
  And validation is retried automatically when the API is available
~~~

---

## Epic E4 — Fraud, refund accuracy & audit

### US-12 · Fraud escalation queue
**As a** fraud analyst, **I want** returns with fraud signals routed to a dedicated queue with the refund on hold, **so that** suspected abuse is investigated consistently before money is refunded.
**Business value:** Consistent fraud handling (BR-04). **MoSCoW:** Must · **Points:** 5 · **Requirements:** FR-03, FR-07, BR-04

~~~gherkin
Scenario: High risk score escalated
  Given a validated return from a customer with risk score 75
  When triage runs
  Then the route is "Fraud escalation"
  And the refund is held until a fraud decision is recorded

Scenario: High-value frequent returner escalated
  Given a validated return worth £450 from a customer with 6 returns in the last 12 months
  When triage runs
  Then the route is "Fraud escalation"

Scenario: Fraud not confirmed
  Given a fraud analyst concludes the return is legitimate
  When the analyst records "Fraud not confirmed"
  Then the return moves to manual review for a refund decision

Scenario: Fraud confirmed
  Given a fraud analyst confirms fraud
  When the analyst records "Fraud confirmed" with a reason code
  Then the refund is declined
  And the customer receives a decline notification without disclosing fraud scoring details
~~~

### US-13 · Accurate, non-duplicated refunds with audit trail
**As a** finance controller, **I want** every refund issued to the original payment method for the approved amount exactly once, with a full audit trail, **so that** refunds are right first time and reconcilable.
**Business value:** Rework target ≤ 2% (simulated 1.42%); zero duplicate refunds. **MoSCoW:** Must · **Points:** 8 · **Requirements:** FR-11, FR-12, FR-14, BR-06

~~~gherkin
Scenario: Refund to original payment method
  Given an approved return for an order paid by card
  When the refund is issued
  Then the refund goes to the original card
  And the amount equals the approved amount

Scenario: Partial approval
  Given an agent partially approves a return for £60 of a £90 item value
  When the refund is issued
  Then the refund amount is £60

Scenario: Duplicate refund instruction
  Given a refund for return "RMA-00456" has been completed
  When the same refund instruction is sent again with the same idempotency key
  Then the payment service returns the original result and no second refund is made

Scenario: Audit trail complete
  Given a return has been validated, triaged, decided and refunded
  When an auditor opens the return's audit log
  Then the log shows validation result, route, rule version, decision, user, timestamps, refund instruction and notifications
~~~

---

## Epic E5 — Customer communication & performance insight

### US-14 · Status tracking, notifications and KPI reporting
**As a** Customer Care manager, **I want** customers to see return status and receive milestone notifications, and operations to have a daily KPI extract, **so that** "where is my refund" contacts fall and performance is managed against targets.
**Business value:** Repeat-contact target ≤ 10% (simulated 7.60%). **MoSCoW:** Should · **Points:** 5 · **Requirements:** FR-09, FR-13, FR-15, BR-05, BR-07

~~~gherkin
Scenario: Customer views status
  Given I have an approved return that is in transit
  When I open the status link
  Then I see "In transit" and the expected refund trigger

Scenario: Milestone notifications
  Given my return moves from approved to refund issued
  When each milestone is reached
  Then I receive an email for "approved" and "refund issued"

Scenario: Status link security
  Given someone opens a status link with an invalid or expired token
  When the page loads
  Then no return details are shown and they are asked to sign in

Scenario: Daily KPI extract
  Given returns were processed yesterday
  When the daily extract job runs
  Then a file with one row per return is produced containing timestamps, route, manual touches, contacts, SLA outcome and rework flag
~~~
