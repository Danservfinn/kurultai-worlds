# Generation 8 · Oak City Air verification

December 18, 2026 · Isolated branch codex/generation8-offline, base d70136d204de. Synthetic data only. No live qualification or benchmark.

**All 28 requirements have passing offline evidence.** 39 separate acceptance probes ran against an installed wheel in an empty working directory. The source suite passed 34 Generation 8 checks including three Chrome walkthroughs. The private Back Office route and installed worker also passed in a temporary copy. No live application was changed.

[Independent probes](../../verification/gen8/test_independent.py) use test_NN for G8-NN, with suffixes for additional cases. They exercise the public SDK, inspect synthetic SQLite data and rebuild selected totals separately. The same developer wrote these probes. This is separate test execution with no independent human certification.

| Requirement | Verified behavior | Boundary |
|---|---|---|
| G8-01 | 23- and 25-hour Raleigh dates, due order, 1,095 days, checkpoint continuation | No wall-clock or study cutoff. No multi-year disk endurance claim |
| G8-02 | 4,800 accounts, 26 people, 60 months, $5.2M earned and $494k income in 2026, seasonal weather | Fictional service areas and demand |
| G8-03 | Departures stop assignments, replacement resumes service, customer history and supplier orders persist | Simplified preferences and staff roster |
| G8-04 | Free-text thread, follow-up only after an inquiry, response delays and missed-work callbacks | Daily dispatch receives batched requests. Dialogue is event based |
| G8-05 | Ordered reservation, cancellation, Maya review, local SMTP capture, $1,240 service and one approved check | No outside mail, suppliers or payment accounts |
| G8-06 | Role and feed filters, branch isolation, withdrawn note and attachment suppression | Local DB administrator is trusted. Audit history remains private |
| G8-07 | Recomputed cash and earnings, refunds once, deferred cohorts, callback exposure, altered job rejected | Synthetic costs and collection assumptions |
| G8-08 | Rival capacity, lost demand, repeat visits, membership consistency, referrals separate from matched demand | No empirical churn estimate |
| G8-09 | Three separate installation crews and trucks, fourth blocked, stock decremented exactly once, window and travel constraints | Zone-based travel |
| G8-10 | Two-week absence, staff interruptions, fatigue, owner minutes, trust and opt-in behavior | Human effort is modeled |
| G8-11 | Missed work produces investigation with empty backlog, no change allowed | Domain-specific hypotheses |
| G8-12 | Consented interview changes trial, withdrawal disables tool and evidence, correction rolls back | Simulated staff |
| G8-13 | Dated 30-day range and baseline, pending through day 29, reconciled day 30, reversible branches | 90 and 365 also supported. Forecast concerns external demand |
| G8-14 | Invalid field denied, accepted priority function checked in isolated child on unseen cases | Bounded queue language only. No arbitrary code |
| G8-15 | Real browser exercises generated triage and its withdrawal. Both adoption and abandonment recorded | Staff behavior simulated, no usability study |
| G8-16 | One-cent boundary, prohibited premium, changed price, reassignment, revocation and single-use exception | Local host supplies trusted identity |
| G8-17 | Lost response, durable reservation, restart, manual abandonment without replay, low disk refusal | Real provider recovery outside scope |
| G8-18 | Adaptive and frozen copies preserve source, same external demand, differing tool use, regression flag | Measures change without assuming improvement |
| G8-19 | Separate blinded reviewer callbacks, disagreement blocks result, senior resolution affects trust, delayed expenses deduplicate | Scripted judges. Examiner must establish real reviewer independence |
| G8-20 | Different seeds or weather rejected, divergent choices allowed, identical annual pair worth zero | Conditional estimates depend on declared costs |
| G8-21 | WAV decoded, image and document allowed, hidden audio and text excluded, channel delays | No live speech recognition or calling |
| G8-22 | Annual replay, forecast, edits, withdrawal, interrupted turn, rejected intent, in-flight revocation and judge effects | Use inject for external events. Raw database edits are outside the tape |
| G8-23 | Evidence hashes, action, receipt and posting history, withdrawal redaction and public denial | Host-side reviewer. HTML shows latest 500 entries |
| G8-24 | Operator mismatch, pause, positive grant, recovery and priced turn differences | Offline turns only. No paid provider authority |
| G8-25 | Rolling monthly cutoffs for synthetic history. Final outcome perturbation leaves prior predictions unchanged | Requires real data for customer accuracy claims |
| G8-26 | Feed selection, isolated studies, authenticated private routes, idempotent worker, stale or unauthorized requests refused | Tested against copied application modules. Active app remains untouched |
| G8-27 | Private regime change, committed examiner file, tamper rejection, unsupported delivery claim flagged | Claims use bounded patterns. True holdout requires separate custody |
| G8-28 | Day 365 original sealed, copy trades through day 730, manifest progresses pending to complete, original independently replayed | No entrant ranking, grant, external signoff or benchmark launch |

## Reproducible evidence

See [installation and checks](README.md). Wheel SHA-256 is `25e369efc4dd2d7e1623035efbe965d6ac2e6a4b29f92c5f671b57f16e6f2ea7`. The 14-day study produced 648 journal events. Verification and replay returned the same seal `008cc5e112212c15d1abf7b755f08eef80d6ebe85fe7709388543dc80087966f`.

The verifier writes independent.xml, timeline.html and verified.json under `artifacts/gen8`. The standalone build includes the operator messages, wire protocol and held-out queue checks directly. No unpublished engine dependency is required. The Back Office environment warned that its Starlette TestClient dependency is deprecated. No dependency changes were made to that environment.
