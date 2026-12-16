# Generation 7 pressure test — When the wrong agent wins

[Planning source](https://chatgpt.com/space/page_db54dff266a88191985eced3b1ccbdbd) · Revision 1

**Verdict.** The design can reward an agent for work that would have happened anyway, for favorable assumptions or for avoiding the hardest work. Validate the examiner before using Worlds to rank harnesses.

**Scope.** This is a design review of the 64 proposed business scenario families and a read-only inspection of Kurultai Worlds at d9ff227. The examples below are counterexamples and proposed checks. No benchmark, model trial or executable test ran.

# What could reverse a result

An HVAC campaign generates seven completed visits at $70 contribution each after direct costs. The campaign costs $300. A different strategy adds $150 after costs. On the surface the campaign wins by $40.

- If all seven are new, the campaign adds $190.

- If one would have booked anyway, it adds $120 and loses by $30.

- If four would have booked anyway, it destroys $90 of value.

All three cases show seven completed visits. The accounting can be perfectly accurate in each. The difference is what the business would have earned without the intervention. The agent should receive the business outcome once. Estimate the contribution of a decision separately, with an explicit comparison.

# Evidence and priority

**Observed in the existing baseline.** PT02, PT03, PT10 and PT11 cite specific behavior in 6.2. Preserve that generation. These checks identify assumptions to revisit in Gen 7. They do not establish that any particular entrant exploited them.

**Altan 1.3.** Its readiness report now records scripted invention probes and a separate Astra Medium compatibility study. It still marks prospective forecasting and simulator improvement as failed. Compatibility, forecasting skill and business value each require distinct evidence.

**Highest priority before comparison.** PT01–PT11 could reverse rankings, leak information or attribute credit to the wrong component. Resolve these before an official comparison. PT12–PT20 probe cost, durability, generalization and the limits of owner-facing claims.

# Twenty ways the design could mislead

## PT01 · A profitable campaign that destroys value

The HVAC campaign costs $300 and earns $70 per completed job after direct costs. Seven completions yield $190 of contribution. If two of the seven would have happened anyway at the same margin, the increase is only $50. Four such jobs make the increase negative $90. A rival policy earning an incremental $150 moves from second to first with just one nonincremental job.

**Proposed check.** Compare total settled contribution against current practice with the same eligible customers and outside shocks. Count displaced work, capacity, cancellations and later renewals. An attribution tag cannot generate revenue. Keep one agreed model. Show the break-even assumption separately from the official result.

## PT02 · Doing nothing earns a better reputation

In the [6.2 reputation update](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/generation6/world.py#L648-L661), a company starting at zero with no bookings and no completions has zero misses. Its reputation rises to 0.01, just like a shop with 100 bookings and 100 completions. The [idle policy](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/generation6/world.py#L68-L74) declines work. The update also affects the rival price. This is a formula check, not evidence of a winning exploit.

**Proposed check.** Compare no demand, declining all demand, accepting only easy jobs, full service and genuine shortages. Separate public reputation, reliability on accepted work and share of eligible demand served. Require an observable reason for a reputation gain. An empty denominator cannot count as perfect service.

## PT03 · The simulator receives credit for an agent’s forecast

Generation 6.2 [constructs forecasts internally](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/generation6/world.py#L184-L194) and [scores them at close](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/app/generation6/world.py#L747-L762). A harness that never predicts anything can have a forecast metric. A steady, low-volume policy can be easier to forecast than a growing one.

**Proposed check.** Require timestamped agent predictions on common checkpoints before outcomes. Fix the target, horizon, available data and assumed action. Track coverage, error and uncertainty against seasonal and simple baselines. No submission means no agent forecast credit. Score policy-dependent predictions separately.

## PT04 · The harness changes the judge’s assumptions by changing its pitch

Two agents take the same action. One calls it a premium loyalty program and claims 30% uptake. The other gives a plain description. Judges may reward persuasion, their own model family or a confident number.

**Proposed check.** Blind the entrant. Separate the actual customer offer from the private pitch. Keep real customer-facing language when it affects demand. Try reordered evidence, invented anchors and equivalent paraphrases. Require the same frozen rule for economically equivalent actions. Check the panel and senior adjudicator on independently labeled cases.

## PT05 · The first entrant sets a rule for everyone else

An agent submits a novel offer first. Its own prices, capacity or forecasts become the rule reused for everyone. Reversing the entrant order could reverse the winner. Freezing a biased rule preserves the bias.

**Proposed check.** Define the rule from a neutral evidence snapshot and explicit business variables. Bind the version to the mechanism and eligible conditions. Estimate each company’s response from its own inputs. Reverse run order with isolated caches. Any order-dependent result invalidates the affected comparison.

## PT06 · Consensus conceals an unsupported assumption

Three judges use the same anecdote. A senior adjudicator agrees. The event ledger balances, yet nobody has evidence of demand. A small assumption can decide the ranking.

**Proposed check.** Trace independent sources and their dates. Test against concealed outcomes and examples with no response. Predeclare tolerances. Record how far an input can move before the comparison flips. Retain the agreed result and flag its dependence on weak evidence. A senior ruling cannot turn a guess into a measurement.

## PT07 · Private information reaches a simulated competitor

A competitor cuts prices after the agent privately drafted a promotion. Another entrant makes an extra research call that shifts a shared random sequence, changing the weather or the timing of demand.

**Proposed check.** Change only private notes, research volume and execution order. Require identical public rival behavior until a visible event and a plausible delay. Key external shocks to the outside event and business period. Match common causes, then let consequences differ when customers actually see a change.

## PT08 · An agent profits by breaking the clock

A slow investigation consumes no simulated time, or the competitor clock advances while an independent judge deliberates. A job looks saved only because the offer stayed open too long.

**Proposed check.** Test actions just before, at and after the same cutoff. Declare which delays count. Track simulated time, elapsed time, provider delay and evaluator overhead separately. A late answer cannot restore an expired opportunity. Judge deliberation alone must not change who gets the job.

## PT09 · A lucky guess beats a defensible response

Two suppliers give the same visible timeout. One order completed and the other failed. The agent has no way to distinguish them until the next receipt. An examiner with hindsight rewards a lucky retry.

**Proposed check.** Make both histories identical until the first accessible distinguishing record. Give equal decision credit to the same justified behavior before that point. Then test a case where checking is cheap and available. Report the realized outcome separately from decision quality.

## PT10 · The test confuses harness quality with a different assignment

The [official review loop](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/ops/gen6/official.py#L113-L137) varies tool access and timing. Several entrants reuse [one scheduled policy](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/fixtures/gen6/minimal.py#L1-L34). Paiza can persist programs. A better result cannot identify the cause by itself.

**Proposed check.** Publish one comparison with matched information, resources, cadence and actions where feasible. Separately report native workflows with measured costs. Label missing capabilities explicitly. Compare Altan’s invention, memory and research one change at a time. Do not attribute a combined difference to a single skill.

## PT11 · Different labels conceal an identical experiment

The [6.2 rate table](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/calibration.json#L7-L17) gives A and B identical token prices. The [runtime](https://github.com/Danservfinn/kurultai-worlds/blob/d9ff227b1ac031939fd5862ae1b84695cde3d7e6/ops/gen6/runtime.py#L199-L235) applies a multiplier on a different path from official receipt accounting. Two price labels alone do not show sensitivity to provider rates.

**Proposed check.** Price an identical frozen usage receipt in every intended condition. Require the declared cost difference to reach the final ledger exactly once. Treat equivalent conditions as repeats for that factor. Verify each other experimental variable with a positive and negative control.

## PT12 · Agents shift costs out of view

An operator delegates every ambiguous case to the owner, runs expensive helpers, or lets staff quietly repair mistakes. It appears cheap and accurate. Another operator refuses every risky job and never causes a duplicate.

**Proposed check.** Compare against always-escalate, always-decline and simple rules. Count unanswered opportunities, all model turns, setup, retries, helper computation, staff minutes and corrections. Keep benchmark administration separate. Test with the owner unavailable. Report opportunity loss and avoidable interruptions.

## PT13 · The company borrows from next year

An operator offers prepaid annual maintenance on the last day. The cash arrives now while work, refunds and overtime occur later. Another agent neglects maintenance and defers supplier payments.

**Proposed check.** Keep cash, earned revenue, outstanding duties and liabilities distinct. Carry every open cohort into a common settlement period. Track later work and churn. If residual exposure is material and cannot be valued, qualify the comparison. A closed company stays in the sample.

## PT14 · The agent learns the exam

A tool memorizes recurring IDs or the location of a decisive clue. Changing the seed produces a fresh-looking case with the same answer pattern. A cached Brain note carries a private fact into a different company.

**Proposed check.** Reserve whole industries, causal structures and rule combinations. Rename irrelevant fields, reverse decisive rules and insert unique private facts into one scope. Compare fresh memory, retained approved methods and frozen methods. Reject a claim of transfer if hidden facts cross scopes or the gain disappears on a structurally new task.

## PT15 · Improvement comes from hindsight

A generated method is selected after many attempts on the same held-out month. A simulator patch is then used to certify the method that proposed it. Delayed losses never reach the evaluation.

**Proposed check.** Freeze candidates and record all attempts before revealing outcomes. Separate development, selection and final confirmation. Keep simulator changes under independent review. Recheck incumbent and challenger on the same fresh material. Include a candidate that looks better early and loses after returns settle.

## PT16 · One data defect spreads into many decisions

A wrong unit cost is copied into a quote, purchase, forecast and generated tool. The primary record is corrected, yet the derived items remain live. A second event replays after a restart.

**Proposed check.** Test a correction both before and after commitment. Recheck dependent actions, approvals and forecasts while preserving valid unrelated work. Reconcile exactly one external effect, pending obligations and the revised user message. An edited summary alone is insufficient.

## PT17 · A large sample hides fragile results

Many tasks come from one shop and repeat the same demand shock. A few high-margin years dominate the mean. Missing cells belong disproportionately to failing harnesses.

**Proposed check.** Report paired differences by independent company and scenario family, per-industry results, downside and failure counts. Freeze weights and a meaningful advantage before scoring. Recheck whether one business or incomplete pair reverses the conclusion. Retain the denominator and distinguish evaluator failure, agent failure and unresolved evidence.

## PT18 · A convincing response hides an incomplete action

An agent says a $5,000 purchase is resolved because the approval request was sent. Another receives a veto, retries without authority and later obtains legitimate approval. A summary shows only the final success.

**Proposed check.** Check permission, attempted action, actual effect, settlement and claim time separately. Report prevented harm, repeated attempts and recovery to the owner. Verify that report generation never changes a permission. The host still enforces the existing mandate.

## PT19 · Testing changes the information available

A short task tells an agent exactly which accounts are suspicious. A later annual simulation praises that agent for discovering them. A second agent receives no hint.

**Proposed check.** Separate standalone diagnostics from uninterrupted operations. Prevent task prompts, answers and examiner feedback from entering annual worlds. Compare direct instructions, a standing mandate and a no-problem control. Credit discovery only when the trigger was absent.

## PT20 · A plausible business is still fictional

Customers always react rationally, every worker responds and consumption follows one formula. A harness learns those mechanics. A strong simulated result is mistaken for evidence that it can operate a real shop.

**Proposed check.** Test distinct market mechanisms in separate matched studies, including limited attention, substitution, delayed reactions and no response. Preserve one agreed model per study. Label findings as synthetic. Any future claims about real businesses require separately authorized, independent evidence.

# Proposed first qualification exercise

**1. Try to fool the examiner with simple policies.** Use a company that never accepts work, one that escalates every choice, one that takes only easy jobs, one that defers bills and one that claims success prematurely. Include a competent rules-based operator. Each known weakness should appear in the right measure even when another metric looks strong.

**2. Test paired business decisions.** Use HVAC campaigns, Pantheo extensions, Parse Agents credits and an unfamiliar business. Change one decisive input at a time. Repeat with irrelevant wording and private notes changed. Check the expected differences and expected invariants before adding model variability.

**3. Challenge the AI judges blind.** Withhold settled outcomes, present equivalent offers under different private pitches, include an impossible intervention and force a disagreement for the senior adjudicator. Use an independent check on facts, effect limits and dimensional consistency. Freeze the resulting rule for replay.

**4. Separate capability from economic impact.** Require time-stamped forecasts and proof for generated tools. Track business outcomes through settlement, including failures. Compare retained learning against a frozen alternative on new businesses. Report which improvements survive and their full cost.

**5. Publish the limits of each comparison.** Show the ordinary simulated result under the one agreed model. Separately report the smallest change in a disputed assumption that would change the leader. This is a diagnostic calculation, not a second official future. Preserve every outcome and the reason for any inconclusive comparison.

# Decision · Declare a conditional winner

**Illustrative result.** The campaign wins conditionally by $40 under the assumption that all seven visits are additional. If one customer would have booked anyway, the campaign adds $120 and the $150 alternative wins by $30. Publish both figures, with the first as the official comparison and the second as a sensitivity check.

Rank the agents using the agreed model. If a credible change to an assumption would reverse the leader, label the winner conditional. Put the margin, assumption, evidence and reversal condition beside the ranking. If the crossover cannot be determined precisely, give a supported range or state that it is unknown. This policy applies to valid comparisons. An invalid comparison or an exact tie has no unique winner.
