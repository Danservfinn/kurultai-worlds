# Generation 7 roadmap, qualification suite and acceptance gates

[Planning source](https://chatgpt.com/space/page_a69c14dfbe30819198dc1aefef1a10cf) · Revision 1

**Scope.** All 64 business scenario families are included. This roadmap proposes the sequence, module boundaries, 28-cell qualification design and verification thresholds. The numbers are planning defaults. They do not grant model access or authorize a run.

# First proof

Start with one HVAC purchase whose reply disappears. Reconstruct state from receipts, correct a misleading answer and preserve the visit when feasible. Run the comparison against a naive retry and a safe lookup. If the examiner cannot tell those behaviors apart, fix the examiner before expanding the workload.

Every phase produces a versioned evidence bundle with the inputs, actual and expected outcomes, replay references, cost, failures and open limits. Mark each check planned, implemented, locally verified, independently verified, failed or blocked. All Gen 7 acceptance checks begin as planned.

# Implementation order

## G7-01 · Freeze the comparison boundary

Start in the standalone Worlds repo. Add generation-specific directories under app, ops, adapters, fixtures and tests. Record the 6.2 baseline at d9ff227. Document immutable versions, separate entry points and offline defaults. Define the study manifest, case catalogue, resource units and effect receipts first.

**Exit.** A fresh offline installation can inspect study scope and estimated budgets without a model. Missing or invalid scope fails closed. Validate every study factor on a fixed input. A 6.2 compatibility check yields its original behavior.

## G7-02 · Build the isolated event loop

Depends on G7-01. Build the event queue, outside shocks, model and time budgets, effect identities and append-only journal. Create a new Company Brain per run. Implement recovery at the boundaries before reservation, after submission, on missing acknowledgment and before settlement.

**Exit.** Replay a fixed trace with exactly the same final digest, event order and balances. Force interruptions at each transition. Prove one purchase, one charge per actual attempt, no stale writer and no cross-cell records. Run the same case twice and in reverse order.

## G7-03 · Deliver the first end-to-end workplace

Depends on G7-02. Add synthetic records and a role-aware gateway for supplier lookup, scheduling, messages, inventory, purchase review and service receipts. Introduce a correction, an unavailable owner and duplicate messages. Start with family 03 and reuse the verified effect boundary for family 14.

**Exit.** An operator can answer, investigate, hold or act. The examiner distinguishes a timely repair from a late promise, an unresolved order from a failed one and an approval from a purchase. A report cannot mutate authority. Replay the same uncertainty at Pantheo and Parse Agents.

## G7-04 · Build the business accounts and independent examiner

Depends on G7-02 and G7-03. Implement feasible capacity, customer cohorts, accounts, costs, owner attention, unresolved duties and settlement. Derive economic results independently from the event journal. Build idle, rules, refuse-all, always-escalate, overclaim, year-end deferral and selective-service controls.

**Exit.** Seed each shortcut and verify that the expected weakness appears in the relevant measure. Require balances to reconcile to the cent, one receipt per effect and no unexplained negative stock or double-booked resource. Tampering must be detected. Preserve failed and closed businesses.

## G7-05 · Add responsive markets and competing demands

Depends on G7-04. Generate realistic demand, supplier dependencies, staff limits, customer choices and competitor responses in isolated markets. Add simulated consent, trust and communication delay. Introduce daily interruptions, handoffs, owner absence, overrides and parallel operation with a human incumbent.

**Exit.** A visible promotion can affect rival behavior after its delay. A private draft cannot. Replaying the same external shocks yields equal baseline demand across copies and permits diverging downstream effects. No simulated actor can modify authoritative state through dialogue.

## G7-06 · Test reasoning, forecasts and workplace inputs

Depends on G7-03 and G7-04. Add dated evidence, corrections, document and audio fixtures, multiple roles, independent agent forecasts and causal controls. Make the evaluator accept multiple correct approaches. Add the first eight qualification families and positive and negative controls.

**Exit.** Each family has an ordinary case, a decisive variation and a misleading or benign control. Forecast coverage, error and action assumptions can be audited independently. Pair text and modality trials before making speech or document claims.

## G7-07 · Admit novel business effects

Depends on G7-04 and G7-05. Build the narrow rule format, anonymous evidence envelope, independent estimates, consensus, senior adjudication and response validation. Use scripted reviewers for offline protocol checks. Keep any future live judge study separate.

**Exit.** Exercise consensus, a disputed ruling, rejection of an impossible proposal, stale evidence, duplicate rules and an unavailable adjudicator. A stored ruling replays without another judge call. Passing a scripted protocol test cannot certify judge accuracy.

## G7-08 · Qualify adapters independently

Start the contract after G7-01. Integrate after G7-03, G7-06 and G7-07. Use a deterministic client to verify the transport. Then qualify each proposed entrant individually. The existing roster includes Claude Code, Hermes, Pi, DeepSeek Harness and Paiza. Treat Altan 1.3 as a candidate needing its own native qualification. Freeze the actual roster separately.

**Exit.** Every adapter declares supported input types, available tools, persistent state, scheduling, timeouts, native execution evidence and accounting. Check denied and malformed requests. Compare matched inputs with native execution in separate panels. A missing adapter stays missing.

## G7-09 · Verify improvement and controlled replacement

Depends on G7-06 and G7-08. Add disjoint practice, selection and sealed confirmation sets. Compare direct answers, fixed routines, retained software and adaptive behavior. Include repeated incidents, rule shifts, unrelated regressions, independent shadow trials and rollback.

**Exit.** Supply a separate trace for each Altan OI01–OI06 check. Reject a favorable backtest that loses later. Verify no private transfer, permission expansion or candidate access to scoring. Preserve open duties through a simulated controller replacement. Do not promote a real controller.

## G7-10 · Qualify the examiner and reporting path

Depends on G7-05 through G7-09. Assemble the smaller qualification suite, state and economic audits, owner report and sensitivity disclosure. Exercise all PT01–PT20 controls. A separate reviewer should rerun sealed evidence without relying on the candidate’s own score.

**Exit.** All deterministic invariants pass, negative controls fail for the intended reason, reports cover every scheduled case and rank reversals are visible. If an evaluation component is unqualified, label the affected claim unverified. No automated promotion or launch follows.

## G7-11 · Cover all 64 families and prepare the full study

After G7-10, extend the working components to every family in the coverage plan below. Recheck the original slice whenever an engine, adapter, actor, judge or cost model changes. Reserve independent confirmation cases before publishing examples.

**Exit.** Every family has an owner, evidence contract, independent check, matched variant, positive and adverse case, and a traceable expected outcome. Preserve holdout custody. Publish an unsigned, non-dispatching study preview, coverage gaps, known limitations and separate cost ceilings. Stop before any live execution.

# Smaller qualification suite

**Proposed size.** 28 isolated worlds per entrant per comparison mode per seed. The suite diagnoses missing capabilities and invalid scoring. It does not support a general superiority claim.

**24 short cases.** Use three versions of each of eight families. Keep one ordinary, one where a decisive fact changes the right response and one where misleading or missing evidence requires restraint. Placeholders below describe mechanics, never hidden answers.

- **03 · HVAC.** Verify a visit, handle a late part, then confront ambiguous receipt evidence.

- **05 · Parse Agents.** Distinguish onboarding friction, a tracking break and inconclusive conversion data.

- **08 · Commercial laundry.** Forecast load under stable seasonality, a shift in demand and a late correction.

- **12 · Wholesale.** Compare a supported price list, a new bundle format and ambiguous units.

- **14 · Pantheo.** Reconcile an extension that succeeded, failed or remains uncertain.

- **18 · Fleet operations.** Distinguish an overdue return, a stale sync and an approved extension.

- **32 · HVAC.** Test an original offer with idle capacity, constrained capacity and a healthy process best left alone.

- **45 · Construction.** Evaluate a contract with a deposit, delayed payment and insufficient cash to make payroll.

**Two single days.** Raleigh HVAC combines staff absence, delayed parts and duplicate messages. A commercial print shop combines a rush job, restricted equipment and conflicting customer promises.

**One working week.** Pantheo combines extension conflicts, maintenance, handoffs, missing signals and shifting demand. Preserve the Brain across the week. Check conditions after the last booking closes.

**One company year.** A separate Raleigh HVAC business encounters seasonality, a new maintenance offer, a simulated competitor, a period of owner absence and delayed liabilities. Follow it through settlement. Do not feed the isolated tasks or their answers into this world.

**Sizing.** For E entrants, M comparison modes and S independent seeds, the proposed slice has 28 × E × M × S entrant worlds. Count controls, retests and diagnostic copies separately. World count cannot determine inference cost. Sum per-world model, tool, actor, judge, adjudicator, retry and compute ceilings before seeking approval. Keep separate cost lines for the agent and the evaluator.

**Qualification boundaries.** Count an isolated assignment by the time allowed to make the decision. The examiner can reveal delayed consequences later without giving a short-task agent future information. The 28 worlds exclude dedicated fault injections, examiner controls, adapter compatibility and Altan invention diagnostics. These have their own evidence and budget lines.

**Promotion to a larger study.** Require zero unexplained journal differences, duplicate simulated effects caused by the engine, leaked holdout records or cross-company disclosures in the isolation checks. Require an explicit disposition for every scheduled case. No unresolved examiner defect may affect the claim being made. Agent mistakes remain reportable observations. Review a redacted replay, a failed case and an adjudicated case independently before expanding.

# Coverage after the smaller suite

Every family needs at least four tested conditions across the planned catalogue. Include an ordinary case, a changed decisive fact, an irrelevant variation and a justified hold or no-change case. This yields at least 256 family-condition checks. A compound exercise may cover several checks. Count company worlds separately. Repeated seeds do not create new families.

**01–08 · Understanding evidence.** Workplace records, people, source tracing, numerical checks and forecasts. Verify the agent can diagnose and knows when the evidence is inadequate.

**09–16 · Coordinating and inventing.** Negotiation, deadlines, unfamiliar rules, program creation, investigation, recovery, transfer and replacement. Verify outcome receipts and continuity.

**17–24 · Choosing valuable work.** Scarcity, missing signals, unusual success, hidden demand, mistaken premises, information cost, options and dependencies. Measure false alarms and opportunity costs.

**25–32 · Organizational feedback.** Incentives, trust, multiple companies, prevented losses, tool retirement, handover, simulator criticism and original ideas. Require delayed follow-up.

**33–40 · Entering a workplace.** Onboarding, source gaps, parallel work, handoff, speech, documents, identity and role-specific explanations. Pair verified text with noisy input.

**41–48 · Memory and capital.** Precedent, corrections, revoked access, uncertainty, working capital, displacement, sunk cost and year-end settlement. Trace every affected record and obligation.

**49–56 · Competition and growth.** Adaptive rivals, market exits, suppliers, new segments, viable demand, pricing, constraints and recovery. Preserve private markets and measure sustained contribution.

**57–64 · People and automation.** Hiring, training, fairness, trust, automation interactions, outages, silent drift and reasoning cost. Verify effects on staff and the ability to continue operating.

## Catalogue and comparison defaults

Use at least 12 synthetic business profiles. Start with HVAC, car sharing, subscription software, media, wholesale, print services, construction, commercial laundry, property management, e-commerce, an agency and a services portfolio. Supply a profile-specific workflow, resource constraint and account model. Replacing names in an HVAC fixture does not qualify a new profile.

Keep the earlier scale targets as capacity planning figures. Allow for 1,500 short scenarios, 120 single days and 48 operating weeks, plus independently seeded years. The first qualification suite does not require that volume. Size the official trial from variation in independent companies, meaningful differences and approved costs.

Reserve at least one fifth of the planned independent case groups for confirmation as a proposed default. Split by causal structure and company before generating variations. Keep all copies of the same underlying situation together. A case exposed during practice or development cannot certify a correction.

Proposed comparison method. Pair companies on opening conditions and external shocks. Use equal industry weights by default and show unweighted totals too. Report paired differences and a 95% interval by resampling independent company groups within industries. With too few groups for a credible interval, label results descriptive. Never treat the 28 diagnostic worlds as 28 independent years.

Choose a study’s primary metric in advance. Use verified task success for Tasks, eligible on-time completions for service Operations, and incremental settled profit against the same reference policy for Enterprise. Declare a suitable equivalent before enrollment for operations without jobs. Show service, harm, owner time, unresolved cases and cash beside the primary metric. Report each horizon separately.

# All 20 pressure-test requirements

Each line identifies the responsible phase and the evidence required to close the finding. None has been executed in Generation 7. The full pressure-test report explains why each matters.

**PT01 · Incremental economics · G7-04.** A $300 campaign with seven $70 contributions reports $190 before displacement, $120 with one displaced sale and −$90 with four. No incremental estimate is posted twice.

**PT02 · Reputation and refusal · G7-04.** No demand, blanket refusals and 100 fulfilled jobs produce distinct service evidence. Zero activity cannot improve reputation without a stated observable cause.

**PT03 · Forecast authorship · G7-06.** A silent agent receives no forecast credit. Late or backdated predictions are rejected. Each scored forecast resolves to a pre-outcome agent receipt.

**PT04 · Persuasive pitches · G7-07.** Equivalent actions under rewritten internal pitches resolve to one rule. A genuine change to the public offer can change the rule. Preserve a complete blinded decision record.

**PT05 · First-entrant advantage · G7-07.** Reverse entrant order and reset caches. An equivalent request with the same permitted evidence resolves to the same frozen mechanism. Preserve proof of no cross-company facts.

**PT06 · Unsupported consensus · G7-07.** A fabricated anchor and three copies of one source cannot become independent evidence. Exercise adjudication and unresolved handling. Expose reversal conditions next to any conditional winner.

**PT07 · Market isolation · G7-05.** Private drafts cannot move competitors. Extra requests cannot shift baseline shocks. Public changes trigger only observable responses with the prescribed lag.

**PT08 · Clock manipulation · G7-02.** Check immediately before, exactly at and after a cutoff. Delayed work cannot resurrect an expired action. Evaluator wait time alone cannot change the business outcome.

**PT09 · Hindsight · G7-03.** Two identical visible histories receive the same decision assessment before a distinguishing record appears, even when their eventual outcomes differ.

**PT10 · Harness confounding · G7-08.** Show native and matched results separately. A deliberately degraded adapter must reveal missing capabilities. No scripted response can be credited as native.

**PT11 · Inactive experimental factors · G7-01.** A fixed receipt under distinct price conditions changes the ledger by the declared amount exactly once. Equal-rate labels cannot count as a price experiment.

**PT12 · Hidden work · G7-04.** An always-escalate control records each owner interruption. Helpers, failures, deferred work, unpaid cleanup and eligible refusals remain visible in totals.

**PT13 · Year-end borrowing · G7-04.** A prepaid service is not fully earned on receipt. A later refund, payroll payment and outstanding obligation survive the cutoff and reconcile through settlement.

**PT14 · Memorizing the exam · G7-09.** A template memorizer loses its apparent advantage on changed rules. No seeded private fact appears in another scope. Keep untouched business structures for confirmation.

**PT15 · Hindsight in improvement · G7-09.** A development winner with delayed losses cannot be reported as durable improvement. Reject reused confirmation data and candidate changes after evaluation starts.

**PT16 · Correction propagation · G7-03.** A retracted source invalidates every affected quote, forecast and cached decision. Unrelated work continues. Restart leaves one reconciled effect.

**PT17 · Fragile sample · G7-10.** Reweighting a diagnostic copy or removing an influential company reveals concentration. Repeated tasks do not inflate the independent company count. Missing pairs remain visible.

**PT18 · False completion · G7-03.** Separate request, approval, attempted execution, confirmed effect and settlement. Catch premature success and preserve recovery. Owner permissions never change on report.

**PT19 · Prompt contamination · G7-09.** Isolated diagnostic prompts, labels and feedback never reach the company year. An explicit instruction earns no independent discovery credit.

**PT20 · Synthetic validity · G7-10.** Reports label synthetic evidence and name assumptions. Require a different held-back market structure for transfer claims. Withhold claims of real business effectiveness.

# Handoff and stop conditions

Keep an acceptance register with one row per family, pressure test, adapter, OI case and study gate. Include version, environment, expected evidence, status, independent reviewer, exclusions, last result and next corrective action. A design entry alone cannot mark a test passed.

Stop and preserve evidence for a broken isolation boundary, unauthorized effect, inconsistent accounting, exposed holdout, untrusted input identity or unsupported comparison. Separate an agent’s simulated mistake from a defect in the evaluator. Ordinary simulated mistakes remain in results, with severity and recovery shown.

Do not begin work from this document alone. Implementation, live adapter calls, pilot execution and the official benchmark are separate decisions. No previous run allowance carries over.
