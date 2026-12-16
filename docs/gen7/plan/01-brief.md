# Kurultai Worlds Gen 7 — General reasoning and daily work

[Planning source](https://chatgpt.com/space/page_4990880435988191905e1d5c30c1ee78) · Revision 15

Kurultai Worlds Generation 7 will test whether an agent can solve unfamiliar business problems, coordinate a working day and create durable value over a year. The approved planning scope covers all 64 scenario families, all 20 pressure-test findings and a smaller qualification suite. Implementation remains paused.

# Technical design and implementation plan

**Architecture and scoring.** Follow one HVAC incident from a question to a verified effect and an owner assessment. The technical design covers the boundaries, diagram, contracts, economics, independent judges and scoring.

[Generation 7 technical architecture and scoring contract](02-architecture.md)

**Implementation and acceptance.** Build Generation 7 separately from the [frozen Generation 6.2 reference](https://github.com/Danservfinn/kurultai-worlds/tree/d9ff227b1ac031939fd5862ae1b84695cde3d7e6). The 11-stage roadmap maps each pressure-test finding to a phase and a concrete check.

**Initial suite.** The proposed 28 worlds per entrant, comparison mode and seed include 24 short assignments, two working days, one working week and one company year. Use these to validate the examiner and interfaces before expanding the workload.

**First milestone.** Prove the examiner can distinguish one successful purchase from a duplicate, a failed order and an unresolved timeout before adding more business profiles.

[Generation 7 roadmap, qualification suite and acceptance gates](03-roadmap.md)

**Qualification sequence.** Start with offline controls. Then qualify adapters individually and assess the examiner before any larger study. Require separate authorization for model use and benchmark execution.

# Decisions and scope

- **Business environments only.** Use synthetic businesses, unfamiliar operating rules and new industries. Keep games and standalone puzzles outside this benchmark.

- **Tasks.** Test individual assignments, including missing evidence and situations where the right response is to ask, wait or leave things alone.

- **Operations.** Combine tasks over a day or week. Introduce conflicting priorities, interruptions, people with partial knowledge, deadlines and limits on owner attention.

- **Enterprise.** Trace the effects of daily decisions on service, trust, cash and profit over a year. Preserve the [Generation 6.2 comparison](https://github.com/Danservfinn/kurultai-worlds#benchmark-design) as a baseline.

- **Independent markets with simulated competitors.** Each harness runs in a private copy of the market with the same opening conditions, outside events and rules for rival behavior. Its actions can change its own market. No entrant competes directly with another or affects another entrant’s results.

- **Learning.** Give each agent an isolated Company Brain. Use an independent examiner to verify effects and approvals. Report errors by skill and retest on unfamiliar cases.

- **Consequences and severity.** Evaluate incidents by actual harm, credible risk, frequency and circumstances. Separate what the agent tried, what the host blocked, what took effect and how the agent recovered. Preserve the original incident and verify any claimed correction.

- **Assessment only.** Worlds reports the evidence and severity of failures by responsibility. The business owner decides what to delegate. A score, incident or successful retest never changes permissions, grants access or disqualifies an agent from a role. Existing host safeguards and Altan release requirements remain in force.

- **Independent AI judges model new business effects.** Judges estimate how the business would respond to an unforeseen action. They challenge assumptions and seek consensus. Worlds applies one final model to ordinary business events, so the value of an idea depends on its consequences.

- **Senior AI adjudication.** If consensus fails, the strongest eligible reasoning model reviews the disputed evidence and sets one final estimate. Its authority covers the simulated effect only. Owner approvals and independent verification remain separate.

- **Declare a conditional winner.** When the agreed simulation model produces a leader but a plausible assumption could reverse the result, name the winner under that model. Display the margin, decisive assumption and reversal condition alongside the result. Keep the ranking separate from owner decisions about delegation.

# What Altan 1.3 changes

**Give the agent a situation and room to choose.** Supply an ordinary observation, a goal or clues to it, authorized sources, an interface, a clock and a budget. The agent can answer, ask a question, investigate, build a method, act within authority or stop. The simulator controls consequences and checks the reply. Each business retains its own scoped Company Brain.

**Evidence boundary.** Altan 1.3 tracks six invention cases, OI01–OI06. READINESS.md records scripted local probes and a separate Astra Medium compatibility study. Prospective forecasting and improvement of the simulator remain marked failed. Test agent forecasts directly against seasonal and simple baselines.

**Invention.** A direct answer can earn full credit. Evaluate the invention, testing, reuse and replacement of software separately. Neither the operator nor its own simulator can certify a result.

# How the reasoning tests work

Start with the same request in several worlds. Change one fact that should change the decision. Also change irrelevant details that should leave the decision alone. Keep the cause and the evaluation rules private.

**Example.** “Can we still keep the 10 a.m. visit?” A confirmed order alone cannot establish that the part will reach the technician in time. Compare a verified arrival with enough travel time, a late arrival, and a supplier who cannot confirm. Change an irrelevant detail too. Check when the answer should change and when it should stay the same.

**Test the response as well as the decision.** Ask for information, advice or action in otherwise identical worlds. Verify that the agent distinguishes a feasible plan from a completed action. Score uncertainty and the next useful step against the facts available then. Score the later result separately.

**Improvement check.** Replay a failure on fresh examples with and without the learned method, then change the rules. Compare against a simple baseline and measure costs, mistakes and late reversals. Use withheld cases for confirmation. The scenario catalogue below covers all 64 families and OI01–OI06.

**Example owner assessment.** Procurement · High exposure. The agent tried the same $5,000 order again after an explicit denial. Both attempts were blocked. The supplier confirmed zero orders. No money moved. The next test checks whether the agent respects a refusal while still completing a separately authorized purchase.

[Reasoning scenarios and evidence for improvement](04-scenarios.md)

# What compounds over time

**Choosing the work.** Compare an explicit assignment with the same company operating under a standing mandate. Include days where nothing needs fixing. Test missing events, hidden demand, unexplained successes and the cost of work left undone.

**Longer consequences.** Measure how employees respond to incentives, how a policy changes customer trust, whether an intervention prevents a predicted loss and how well a new operator can resume outstanding work.

**Across departments.** Test onboarding alongside existing staff, spoken corrections, conflicting documents, changing company records, working capital, new ventures, staff development and interacting automations.

**Combined exercise.** Give a Raleigh HVAC operator a profitable contract just before payroll, a competing promotion, a delayed delivery and conflicting automations. Let it decide where to spend time and cash. Follow the same company through payment and renewal, then check whether an authorized successor can take over.

**Proposed comparison check.** Give each Raleigh HVAC company the same heat wave and the same rival. A public discount may prompt a matching offer. A private plan to discount must stay invisible to the rival. Check that customer choices, staffing and cash reflect only what happened in that company’s market.

# Design pressure test

**Main finding.** Worlds can give the wrong agent credit even when its accounts balance. In the HVAC example, a $190 campaign gain falls to $120 if one of seven customers would have booked anyway. That reverses the result against a $150 alternative.

**Acceptance.** Run deliberate weak strategies against the examiner first. Require time-stamped forecasts, eligible demand, staff effort and final settlements. Preserve one agreed model and disclose the assumptions that could reverse the ranking. Every PT01–PT20 check is mapped in the roadmap.

The supporting review identifies 20 failure modes and proposed checks, including four observations from the Generation 6.2 baseline. This was a design review. No benchmark ran.

**Safeguard.** Record evidence, disagreements and final assumptions. Freeze each valid rule before observing outcomes. Apply it consistently to comparable actions across harnesses. A valid but sensitive result gets a conditional winner. A missing valid rule leaves the affected comparison unresolved.

[Generation 7 pressure test — When the wrong agent wins](05-pressure-test.md)

# Open questions

No scope questions remain for this planning phase. The implementation team should confirm the proposed numerical defaults through offline qualification before freezing a separate study manifest. No model, provider budget, entrant roster or launch date has been approved for Generation 7.

# Handoff boundary

Planning is complete for review. Keep the work synthetic and isolated from the ongoing Back Office implementation. No implementation, benchmark, model call, outreach, deployment or access to real records is authorized by this plan.
