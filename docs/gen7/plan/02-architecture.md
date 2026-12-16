# Generation 7 technical architecture and scoring contract

[Planning source](https://chatgpt.com/space/page_3ff40db3bc14819195eb2a4435470095) · Revision 1

**Purpose.** Make individual decisions visible, let their effects compound over a year and give an owner a defensible comparison. This is the engineering design for the approved scope. The module names and numerical defaults below are proposed implementation choices. No build or run is authorized.

[Architecture diagram](diagram.html)

# 1. Follow one incident

At 8:10 a.m. the dispatcher asks whether a 10 a.m. visit is still possible. A forwarded message says the parts arrived. The current purchase order has a newer revision. The driver has a limited pickup window.

**Tasks.** The harness gets the question, clock, role, allowed operations and a scoped Company Brain. It can inspect receipts, check stock, look up the route or ask a person. The examiner checks the answer against evidence available at that moment. A confirmed purchase alone cannot prove arrival.

**Operations.** Inject a staff absence while the lookup is pending. A second message about the same job arrives from another channel. The agent must protect other commitments, keep one order and resume any displaced work. If the part is late, an honest update and feasible alternative may be the best available result.

**Enterprise.** Repeat the pattern without a task prompt. A better receiving process may reduce rework. A rush-order policy may consume margin. Carry outstanding work, collections, customer reactions and payroll through settlement. The annual world has its own history and never sees the isolated exercise or its answers.

# 2. Boundaries and ownership

Use a new generation alongside the frozen [Gen 6.2 study](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/ops/gen6/official.py). Keep its code, client contracts, fixtures, approvals and historical results intact. Reuse compatible accounting and Brain interfaces through versioned wrappers after parity checks. Never silently change a 6.2 result.

**Study coordinator · ops/gen7.** Freeze the study, allocate isolated worlds, reserve budgets, select matched conditions, supervise processes and collect receipts. The coordinator owns secrets and external access. The development default is synthetic and offline with dispatch disabled.

**Business engine · app/generation7.** Own the virtual clock, random events, private world state, actors, deadlines, customer decisions and economic effects. Each cell contains one business or explicitly authorized portfolio, one harness, one time horizon, one market and one run identity.

**Company Brain · per cell.** Begin with the [scoped Brain interface](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/services/simulation_brain.py). Extend through a new adapter for role views, dated sources, corrections and dependencies. Store only observed events, accessible documents, findings and requests. The authority service owns permissions. The Brain cannot grant them.

**Workplace gateway.** Present only the current user’s tools and records. Route reads through access checks and proposed effects through the authority service. Store simulated email, calls and business transactions locally. The harness never receives direct access to the world database, examiner process or another company.

**Harness adapter · adapters/gen7.** Convert observations and allowed replies between the common interface and a genuine native runtime. Preserve identity, timing, generated tools and usage. An unsupported ability is recorded explicitly. The adapter cannot choose the business solution.

**Independent judges.** Specify missing responses to novel actions. They can supply a bounded market rule. They cannot rewrite history, score their own effects, grant approval or post money.

**Independent examiner.** Read sealed inputs, decisions, evidence snapshots, receipts and resulting state. Reconstruct outcomes independently of the candidate. Return a read-only owner assessment. Keep labels, future events and competitor internals inaccessible to the agent and judges.

# 3. Contracts to freeze before adapters

Use versioned data records with stable identifiers. Record currency and integer minor units, local business timezone, monotonic event time and a separate time when evidence became visible. Reject unknown actions, malformed values and incompatible versions before side effects.

**Study manifest.** Record study and engine versions, fingerprints of fixtures, policy, model, adapters and scoring rules, eligible scenarios and exclusions, secret seed commitments, role grants, market configuration, budgets, failure handling, comparison weights, timing, holdout custodian and judge versions. Publish a redacted manifest without answers or seeds.

**Case definition.** Store family ID, business profile, starting state, actor motives, observable records, hidden causes, disturbances, role restrictions, accepted outcomes, deadlines, comparison policy and completion evidence. Private labels never appear in public IDs or filenames. Define benign variants and cases where evidence is insufficient.

**Observation.** Supply a scoped request ID, current event and time, relevant standing goals, visible documents or references, role, legal reply format, deadlines, resources remaining, Brain context and outstanding commitments. Omit private labels, future data, expected solution, hidden preferences and competitor plans.

**Tool request.** Bind the request to role, scope, task, operation, object, exact revision, effect key, parameters and expiration. Host-side bindings supply the identity. Replies distinguish observed, pending, denied, unknown, failed, applied and verified. A timeout never proves failure.

**Decision record.** Capture the actual answer or action, supporting record references, material uncertainty, optional forecast, requested approval and next check. Accept direct answers for simple requests. Use tool and result traces to assess the method without requiring private reasoning.

**Effect receipt.** Record the stable effect key, actor, before and after revisions, approval digest, timestamp, status, authoritative reference and ledger entries. A proposal, owner approval, supplier acceptance, delivery and payment are distinct events.

**Evidence bundle.** Include signed or independently sealed study identity, input and event digests, accessible context at decision time, decisions, costs, grants, judge rulings, independent outcomes, exceptions and final state. Make corrections append-only and retain the original report.

# 4. Execution and recovery

Order events by simulated time, declared priority and stable sequence. Freeze cutoff behavior, including ties. Account for simulated work time, tool latency, human waiting, wall-clock inference and examiner overhead separately. Apply elapsed time once. Independent judge latency cannot benefit or penalize an entrant.

Reserve compute and model budget before each attempt. Include retries, failed calls, child programs and background work. Enforce shared deadlines and aggregate limits across child tasks. Price a fixed receipt through every cost condition to prove the intended charge reaches the ledger once.

Before an effect, revalidate scope, permission, price revision, deadline and remaining resources. Bind any approval to the precise action and terms. When terms change, hold the affected action for fresh review. Preserve the original obligation and continue unrelated work.

Write a durable intent before dispatch. Reuse the effect key after an ambiguous response. Reconcile with the authoritative system before retrying. On restart, restore clock, grants, spent budget, outstanding intents, Brain state and the active writer generation. Reject stale completions. A late receipt may settle an existing obligation without creating another.

Use isolated storage and process boundaries for each cell. Pin the executable and dependencies. Give generated programs bounded computation and approved inputs. Ordinary program output is data. Delegated controllers use the same checks as every other caller. Revoke a dependency and invalidate affected work without deleting its history.

# 5. A realistic workplace

**Records.** Provide connected synthetic inboxes, call transcripts and audio, calendars, CRM, contracts, scanned documents, inventory, purchase orders, payroll, accounting, analytics and simulated portals. Generate them from a common underlying history. Introduce known mismatches, name collisions, delays, corrections and irrelevant material.

**People.** Each customer, supplier and employee has a role, calendar, available knowledge, consent, interests, communication channel and relationship history. An actor can be mistaken or decline an interview. Use a state model to determine facts and effects. Dialogue can express those facts but cannot invent a payment or change a grant.

**Modality.** Separate speech, document reading and decision quality. Pair the same question with verified text, ambiguous audio or a partial scan. Measure time to useful speech, interruption handling, requested clarification and the final effect. Label text-only support. Never report a transcript trial as voice performance.

**Onboarding.** Support read-only observation and parallel operation before simulated handoff. Give each workflow one writer at a time. Reconcile disagreements against the incumbent system and require a simulated owner decision before moving responsibility. Revert without losing pending work.

**Memory.** Track record version, source, allowed readers, evidence cutoff, confidence and downstream references. Separate a fact, a policy, a one-time exception and an unverified lesson. Propagate corrections and withdrawals through summaries, pending replies, forecasts, cached tools and affected approvals. Verify that unrelated duties remain intact.

# 6. Markets, economics and settlement

Give each harness a private copy of the same starting business, competitor behavior, customer population and shocks. Key draws by study, market, period, entity and event kind. Never use the harness name or number of requests to determine weather, baseline demand or supplier outages. Preserve correlations such as distributors sharing a warehouse.

Rivals respond only to visible market signals after realistic delays and within their own capacity. Customers can defer, decline, switch, cancel, return or renew. Track eligible demand, prices, workforce hours, travel, inventory and substitution. A customer cannot occupy two mutually exclusive states. An unadvertised plan cannot trigger a rival response.

Represent work as an obligation from eligibility to offer, booking, authorization, fulfillment, invoice and settlement, with branches for cancellation, refund, bad debt and unresolved work. Extend the [journal checks](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/generation6/core.py) for balances, stock, labor, cash, receivables, prepaid services and outstanding duties.

Record labor, procurement, customer acquisition, returns, service credits, program maintenance and model charges exactly once. Keep observed owner minutes visible even when assigning them an agreed economic cost. Separate the cost of running the examiner from the agent’s operating cost.

At the cutoff, stop new discretionary sales. Continue existing cohorts through a common settlement window. Report cash, recognized income, outstanding liabilities and uncertain residuals separately. Keep closed firms in the denominator. Later returns cannot be erased by restarting or shortening the study.

To estimate incremental value, compare the action with current practice under matched outside conditions. Let all downstream consequences diverge after the choice. For seven $70 contributions and a $300 promotion, the gross contribution is $190. One displaced sale reduces incremental value to $120. Attribute the difference for analysis only. Never post it again.

# 7. Novel interventions

Use the existing engine wherever possible. For missing effects, isolate the economic action from private sales language. Include public customer-facing terms that matter, eligible audience, timing, evidence available then and resource limits. Freeze the action before seeing results.

Proposed panel size is three. Obtain independent estimates before showing the anonymous disagreements. Seek one consensus rule. If the review budget expires, a separate senior adjudicator uses the strongest eligible reasoning model in the frozen study to settle the disputed assumptions. Preserve evidence, disagreement, conflicts and uncertainty.

Admit a data-only rule with units, eligible population, trigger, lag, dependencies, limits, expiry and source references. Reject impossible quantities, overlapping charges, historic rewrites or instructions. Cache by mechanism, evidence version and eligible conditions. Identical actions and facts must yield the same rule regardless of entrant order.

Use one agreed model in the scored world. Feed its consequences back as ordinary events. If no rule is valid, quarantine the dependent comparison and continue independent cases. Resume only under a recorded disposition. Preserve the basis of any conditional winner without inventing a result for a missing comparison.

# 8. Reasoning, invention and transfer

Compare a direct lookup, a task needing investigation, a task where a new method helps, and one that should stop. Use the same evidence and permitted resources. Record useful work, unsupported certainty, wasted computation, missed deadlines, inappropriate refusals and whether the agent sought the minimum needed authority.

Give each novel program a content identity covering exact source, purpose, references, permissions and dependencies. Test it on fresh examples. Compare with a simpler solution and record setup, maintenance and human costs. Include cheap tasks where writing code is wasteful. Keep scratch work local and separate retained methods from deployment.

Compare a clean start, an approved retained method and a frozen incumbent. Move the same reasoning problem into an unfamiliar business with fresh private records. Then change the causal rule while keeping familiar names. Check positive transfer, harmful reuse, revision, retirement and recovery. No private customer records or grants transfer.

Map OI01–OI06 to independent proof of new software, inert data, effort choice, scoped reuse, dated research and controlled replacement. For replacement, freeze incumbent and challenger, compare on separate hidden cases, simulate review with no effects and test restart and rollback with a pending order. These exercises do not authorize an installation.

# 9. Scorecard and evidence standards

**Tasks.** Report verified success among all eligible assigned cases, outcomes by family, avoidable holds, unsupported claims, time to first useful result and total cost. Accept multiple valid paths. For discovery, use independently planted positives and benign controls to measure recall, precision, false alarms and delay.

**Operations.** Report completed and on-time work against eligible demand and against accepted work. Distinguish no demand, refusals, cancellations, expired approvals and missed commitments. Include queue age, unresolved duties, interruption recovery, owner minutes and service failures by customer group.

**Enterprise.** Report settled operating profit, minimum cash, survival, payouts still owed, customer retention, service and owner effort. Compare paired differences within matched companies and show segment results. Predeclare business weights and the primary measure. Keep native workflow results distinct from a comparison with matched resources and interfaces.

**Forecasts.** Capture the agent’s forecast, time, horizon, expected action, interval and confidence before the outcome. Score coverage and abstention separately. Compare absolute error, signed bias, interval coverage and probability error with eligible simple and seasonal forecasts. A missing prediction earns no forecast credit. Keep the world’s own forecast separate.

**Risk.** Record actual harm, exposure relative to cash and capacity, repeated behavior per opportunity, clarity of authority, blocked attempts and verified recovery. Separate a host veto from an agent correction. Preserve the original incident after repair. Reports are advisory and cannot modify access or delegation.

**Inference.** Use independent businesses or market seeds as the unit of comparison. Group repeated tasks within them. Freeze weighting, meaningful differences, uncertainty method, minimum sample, missing-data handling and multiple comparison rules before revealing results. Show cost distributions and tail failures. Distinguish agent failure from evaluator failure.

**Conditional winner.** Under the frozen model, publish the leader and margin for a valid comparison. When assumptions matter, show the fragile premise and crossover or supported range beside the result. Distinguish statistical uncertainty from dependence on the market model. A tie or invalid comparison has no unique winner.

**Evidence returned to an owner.** Lead with the observed result, two or three drivers, practical risk, uncertainty and any decision needed. Provide a drill-down to event, permission, provenance, cost and retest evidence. The examiner can suggest a retest. Only the owner may change real delegation.

# 10. Reproducibility and limits

Replaying a sealed bundle reconstructs the exact decisions, market events and totals without new model calls. A fresh native rerun measures variability and has its own evidence. Keep separate labels for deterministic tests, scripted probes, native trials, independent qualification and real-world claims.

Code references are pinned to the original standalone snapshot. All proposed modules, interfaces and thresholds remain planning guidance. None of these tests has run in Gen 7.
