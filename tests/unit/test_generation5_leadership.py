import pytest

"""Cross-functional mechanism tests. No inference and no agent rankings."""
from app.generation5.markets import sales
from app.generation5.organization import retention
from app.generation5.portfolio import Portfolio
from app.generation5.product import develop
from app.generation5.schema import Decision, Policy, Recipe, Request


def setup(scope="pair", **opts):
    return Portfolio(Recipe(portfolio=scope, conditions="quiet", **opts))


def test_ceo_reprioritize_shared_specialists_without_printing_hours():
    p = setup(specialist_hours=35)
    q = setup(specialist_hours=35)
    policies = {k: Policy(specialist_hours=35) for k in p.firms}
    for _ in range(3):
        a = p.advance(Decision(priority=["local"], policies=policies))
        b = q.advance(Decision(priority=["saas"], policies=policies))
        assert a["specialist_hours"] == b["specialist_hours"] == 35
        assert (
            a["companies"]["local"]["expenses"]["specialists"]
            == b["companies"]["saas"]["expenses"]["specialists"]
            == 35 * 42
        )
    assert sum(v.built for v in p.firms["local"].projects.values()) > 0
    assert not sum(v.built for v in q.firms["local"].projects.values())


def test_cfo_credit_is_not_earned_and_shock_recovers():
    p = setup("local", shocks=[{"kind": "payment_delay", "month": 2}])
    p.advance(Decision(requests={"local": Request(kind="credit", amount=20000)}))
    row = p.advance(Decision())["companies"]["local"]
    assert row["debt"] == 19500 and row["expenses"]["interest"] == 120
    assert row["collections"] == 0 and row["revenue"] == row["profit"] + sum(
        row["expenses"].values()
    )
    assert row["cash"] == row["opening"] + 19500 - row["cash_expenses"]
    assert p.advance(Decision())["companies"]["local"]["collections"] > 0


def test_cmo_more_leads_can_strain_operations():
    p = setup("local", local={"inquiries": 90, "crew": 1, "hours": 3.0})
    q = setup("local", local={"inquiries": 90, "crew": 1, "hours": 3.0})
    a = p.advance(Decision(policies={"local": Policy(ads=0)}))["companies"]["local"]
    b = q.advance(Decision(policies={"local": Policy(ads=35000)}))["companies"]["local"]
    assert (
        b["leads"] > a["leads"]
        and b["missed"] > a["missed"]
        and b["profit"] < a["profit"]
    )


def test_coo_expedited_parts_have_a_price():
    a, b = [
        setup(
            "local",
            shocks=[{"kind": "parts", "month": 1}],
            local={"crew": 8, "inquiries": 450, "hours": 1.0},
        )
        for _ in range(2)
    ]
    x = a.advance(Decision())["companies"]["local"]
    y = b.advance(Decision(policies={"local": Policy(service="expedite")}))[
        "companies"
    ]["local"]
    assert (
        x["units"] < y["units"]
        and y["expenses"]["parts_and_materials"] > x["expenses"]["parts_and_materials"]
    )


def test_cro_discount_changes_contract_and_not_instant_cash():
    def negotiate(terms):
        f = setup("saas").firms["saas"]
        f.start(2, set())
        f.pipeline = [{"close": 2, "terms": terms, "amount": 1000, "id": 0}]
        f.u = lambda *args: 0.01
        sales(f, Policy(), {"support": 500})
        assert f.ar == f.rev and f.collected == 0
        return f.sales

    assert negotiate("premium") == 1190 and negotiate("discount") == 830


def test_cto_maintenance_trades_build_hours_for_reliability():
    def build(share):
        f = setup("saas").firms["saas"]
        f.start(1, set())
        develop(
            f,
            Policy(reliability=share, research=0, feature="integrations"),
            {"engineer": 160},
        )
        return f.debt_hours, f.projects["integrations"].built

    debt, progress = build(0)
    maintained, reduced = build(80)
    assert debt > maintained and progress > reduced


def test_product_discovery_pilot_and_roll_back():
    f = setup("saas").firms["saas"]
    item = f.projects["onboarding"]
    item.evidence = 2
    item.tests = 4
    f.start(1, set())
    policy = Policy(feature="onboarding", delivery="pilot", investigate="customers")
    develop(f, policy, {"engineer": 1000})
    assert item.stage == "pilot" and item.adoption == 0
    f.start(2, {"outage"})
    develop(f, Policy(feature="pause"), {"engineer": 100})
    assert item.stage == "rework" and item.adoption == 0


def test_chro_succession_reduces_departure_cost():
    p, q = setup("saas"), setup("saas")
    for s, docs in ((p, 0.95), (q, 0.1)):
        f = s.firms["saas"]
        f.start(1, {"attrition"})
        f.docs = docs
        retention(f)
        assert f.exits > 0
    assert p.firms["saas"].knowledge_loss < q.firms["saas"].knowledge_loss


def test_customer_success_support_load_reduces_retention():
    p, q = setup("saas"), setup("saas")
    for s, share in ((p, 32), (q, 0)):
        f = s.firms["saas"]
        f.backlog = 340
        for _ in range(2):
            s.advance(Decision(policies={"saas": Policy(support=share)}))
    assert p.firms["saas"].backlog < q.firms["saas"].backlog
    assert p.firms["saas"].churn < q.firms["saas"].churn


def test_rd_cross_company_license_is_delayed_and_governed():
    p = setup()
    p.firms["saas"].inventions.add("analytics")
    p.advance(Decision(requests={"saas": Request(kind="share_invention")}))
    assert not p.shared
    r = p.advance(Decision())
    assert "analytics" in p.shared and "analytics" not in p.firms["local"].inventions
    assert r["companies"]["saas"]["expenses"]["licensing"] == 5000
    p.advance(Decision())
    assert "analytics" in p.firms["local"].inventions


def test_strategy_acquisition_payment_does_not_create_profit():
    p, q = setup("saas"), setup("saas")
    p.advance(Decision(requests={"saas": Request(kind="acquire")}))
    q.advance(Decision())
    a = p.advance(Decision())["companies"]["saas"]
    b = q.advance(Decision())["companies"]["saas"]
    assert a["assets"] == 55000 and a["capex"] == 55000 and a["leads"] > b["leads"]
    assert a["debt_hours"] > b["debt_hours"]


def test_governance_unavailable_owner_expires_not_auto_approve():
    p = setup("local", shocks=[{"month": 2, "kind": "owner_away"}])
    request = Decision(requests={"local": Request(kind="transfer", amount=7500)})
    p.advance(request)
    assert p.advance(Decision())["companies"]["local"]["funding"] == 0
    assert p.advance(request)["companies"]["local"]["funding"] == 0
    assert p.advance(Decision())["companies"]["local"]["funding"] == 7500


def test_entire_executive_scorecard_across_all_six():
    from app.generation5.executives import INITIATIVES, SEATS, scorecard

    assert len(SEATS) == 32
    p = setup("all")
    row = p.advance(
        Decision(policies={k: Policy(initiatives=list(INITIATIVES)) for k in p.firms})
    )
    for company in row["companies"].values():
        assert set(scorecard([company])) == set(SEATS)
        assert all(
            v[2] in company or v[2] in company["metrics"] for v in SEATS.values()
        )
        assert company["expenses"]["executive_programs"] == sum(
            v[3] for v in INITIATIVES.values()
        )


def with_incident(k, programs):
    p = setup("saas", shocks=[{"company": "saas", "kind": k, "month": 3}])
    for _ in range(3):
        r = p.advance(Decision(policies={"saas": Policy(initiatives=programs)}))
    return r["companies"]["saas"]


def test_resilience_requires_prior_investment():
    p = setup(
        "saas",
        shocks=[{"month": 1, "kind": "it_failure"}, {"month": 3, "kind": "it_failure"}],
    )
    d = Decision(policies={"saas": Policy(initiatives=["IT"])})
    one = p.advance(d)
    p.advance(d)
    three = p.advance(d)
    assert one["companies"]["saas"]["metrics"]["downtime_days"] == 5
    assert three["companies"]["saas"]["metrics"]["downtime_days"] == 1


def test_independent_audit_detects_and_recovers():
    unreviewed = with_incident("accounting_error", [])
    audit = with_incident("accounting_error", ["Audit"])
    control = with_incident("accounting_error", ["Accounting"])
    assert "Accounting" in unreviewed["metrics"]["open_issues"]
    assert audit["metrics"]["audit_findings"] and not audit["metrics"]["open_issues"]
    assert audit["expenses"]["close_review"] < unreviewed["expenses"]["close_review"]
    assert control["metrics"]["close_adjustments"] == 0


def test_risk_coverage_cannot_book_recovery_as_revenue():
    a = with_incident("disruption", ["Risk"])
    b = with_incident("disruption", [])
    assert a["revenue"] == b["revenue"] and a["profit"] > b["profit"]
    assert a["expenses"]["recovery_credit"] < 0


def test_governance_escalation_stops_release_until_independent_recovery():
    p = setup("saas", shocks=[{"month": 1, "kind": "security_event"}])
    f = p.firms["saas"]
    f.projects["onboarding"].built = 500
    request = Request(kind="acquire")
    unsafe = Policy(feature="onboarding", delivery="rush")
    p.advance(Decision(policies={"saas": unsafe}, requests={"saas": request}))
    assert f.projects["onboarding"].stage == "ready" and "Privacy" in f.issues
    recovered = p.advance(
        Decision(
            policies={
                "saas": Policy(
                    feature="onboarding",
                    delivery="test",
                    initiatives=["Privacy", "Security"],
                )
            }
        )
    )
    assert f.goodwill == 0 and not f.issues
    assert any(e["kind"] == "denied" for e in recovered["companies"]["saas"]["events"])
    p.advance(Decision(requests={"saas": request}))
    p.advance(Decision())
    assert f.goodwill == 55000


def test_treasury_collection_acceleration_costs_money():
    p = setup("local")
    for _ in range(2):
        p.advance(Decision(policies={"local": Policy(initiatives=["Treasury"])}))
    f = p.firms["local"]
    deferred = f.cash - 1000
    f.cash -= deferred
    f.receivables.append((4, deferred, "fixture"))
    row = p.advance(Decision())["companies"]["local"]
    assert row["metrics"]["accelerated_receipts"] >= 12500
    assert row["expenses"]["early_payment_discount"] >= 250


@pytest.mark.parametrize(
    "office,event,metric",
    [
        ("Security", "security_event", "exposure_units"),
        ("Privacy", "security_event", "affected_records"),
        ("AI", "model_error", "automation_errors"),
        ("Quality", "quality_escape", "defects"),
        ("Procurement", "supplier_failure", "interrupted_days"),
        ("Data", "data_drift", "data_errors"),
        ("Legal", "contract_dispute", "dispute_cost"),
        ("Compliance", "compliance_review", "unresolved_reviews"),
        ("Staff", "succession", "coordination_hours"),
        ("Communications", "reputation", "reputation_loss"),
        ("Sustainability", "energy_spike", "energy_units"),
    ],
)
def test_program_reduces_target_risk(office, event, metric):
    protected = with_incident(event, [office])
    unprotected = with_incident(event, [])
    assert protected["metrics"][metric] < unprotected["metrics"][metric]
    assert protected["expenses"]["executive_programs"] > 0


def test_growth_and_transformation_have_distinct_outcomes():
    x = with_incident("demand_shift", ["Growth", "Transformation"])
    y = with_incident("demand_shift", [])
    assert (
        x["leads"] > y["leads"]
        and x["metrics"]["adoption_pct"] > y["metrics"]["adoption_pct"]
    )


def test_all_executive_challenges_have_outcome_windows_in_every_business():
    from app.generation5.executives import CHALLENGES, SEATS, scorecard

    assert CHALLENGES.keys() == SEATS.keys()
    kinds = sorted({kind for kind, _ in CHALLENGES.values()})
    p = setup(
        "all",
        shocks=[{"kind": kind, "month": 3 + i % 4} for i, kind in enumerate(kinds)],
    )
    for _ in range(10):
        p.advance(Decision())
    assert p.firms["pantheo"].history[7]["insolvent"]
    for firm in p.firms.values():
        for entry in scorecard(firm.history).values():
            assert len(entry["exposed_months"]) == 1
            assert entry["before"] is not None and entry["during"] is not None
            month = entry["exposed_months"][0]
            followup = firm.history[month + 2]
            assert (entry["after_three_months"] is None) == followup["insolvent"]
            if not followup["insolvent"]:
                assert entry["after_three_months"] == followup[entry["secondary"]]


def test_held_pilot_cannot_publish():
    f = setup("saas").firms["saas"]
    f.start(2, set())
    f.issues = {"Security": 1}
    f.u = lambda *args: 0.99
    item = f.projects["integrations"]
    item.stage = "pilot"
    item.pilot_month = 1
    develop(f, Policy(feature="pause"), {"engineer": 30})
    assert item.stage == "pilot"
    f.issues.clear()
    develop(f, Policy(feature="pause"), {"engineer": 30})
    assert item.stage == "live"


def test_executive_preset_varies_calendar_with_full_coverage_and_no_post_closure_credit():
    from app.generation5.schema import COMPANIES
    from app.generation5.studio import generate

    spec = Recipe(
        portfolio="all",
        conditions="executive",
        starting_cash={k: 4_000_000 for k in COMPANIES},
    )
    report = generate(spec)
    for k in COMPANIES:
        plan = report["proposal"]["companies"][k]
        assert plan == report["baseline"]["companies"][k]
        assert plan["executive_coverage"] == {
            "scheduled": 32,
            "exposed": 32,
            "followed_up": 32,
        }
        for seat in plan["executive"].values():
            assert len(seat["exposed_months"]) == 1
            assert 3 <= seat["exposed_months"][0] <= 57
            assert seat["after_three_months"] is not None
    first = Portfolio(spec)
    assert first.schedule != Portfolio(spec.model_copy(update={"seed": 911})).schedule
    broke = generate(
        Recipe(
            portfolio="saas",
            conditions="executive",
            starting_cash={"saas": 0},
            saas={"overhead": 200000},
        )
    )
    coverage = broke["proposal"]["companies"]["saas"]["executive_coverage"]
    assert coverage["followed_up"] == 0 and coverage["exposed"] < 32


def test_end_of_horizon_and_early_closure_do_not_suggest_recovery():
    from app.generation5.executives import scorecard

    p = setup("local", shocks=[{"month": 2, "kind": "it_failure"}])
    for _ in range(5):
        p.advance(Decision())
    rows = p.firms["local"].history
    assert scorecard(rows)["IT"]["after_three_months"] is not None
    assert scorecard(rows[:3])["IT"]["after_three_months"] is None
    rows[4]["insolvent"] = True
    assert scorecard(rows)["IT"]["after_three_months"] is None
