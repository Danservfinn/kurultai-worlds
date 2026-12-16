"""Executive decision surface. Illustrative economics only, including fictional obligations."""

from .state import clamp

# Existing portfolio and operating controls remain the source of these decisions.
OPERATORS = {
    "CEO": ("Chief executive", "Portfolio priorities", "owner_hours"),
    "CFO": ("Finance", "Credit, cash and reserves", "cash"),
    "COO": ("Operations", "Capacity and service", "missed"),
    "CMO": ("Marketing", "Channel and advertising spend", "leads"),
    "Revenue": (
        "Revenue and sales",
        "Deal negotiation and renewals",
        "contract_revenue",
    ),
    "Product": ("Product", "Discovery, roadmap and launches", "launches"),
    "CTO": ("Technology and engineering", "Reliability vs delivery", "debt_hours"),
    "CHRO": ("People and culture", "Hiring, pay, coaching and succession", "attrition"),
    "CX": ("Customer experience", "Support and retention", "customer_backlog"),
    "Innovation": (
        "Research and innovation",
        "Experiments and capability creation",
        "capabilities",
    ),
    "Strategy": ("Corporate strategy", "Market entry and positioning", "fit"),
    "Development": (
        "Corporate development",
        "Acquisitions and integration",
        "acquired",
    ),
    "Knowledge": ("Knowledge and learning", "Documentation and mentoring", "knowledge"),
    "Investment": (
        "Capital allocation",
        "Asset purchases and intercompany funding",
        "capital_deployed",
    ),
}
# role: area, default practice → optional initiative, KPI, dollars/month, domain
INITIATIVES = {
    "IT": (
        "Information systems",
        "Recovery drills",
        "downtime_days",
        180,
        "engineering",
    ),
    "Security": (
        "Information security",
        "Incident readiness",
        "exposure_units",
        240,
        "governance",
    ),
    "Privacy": ("Privacy", "Data minimization", "affected_records", 110, "governance"),
    "Data": (
        "Data and analytics",
        "Reconcile sources",
        "data_errors",
        135,
        "knowledge",
    ),
    "AI": (
        "AI governance",
        "Evaluate automation before expanding",
        "automation_errors",
        180,
        "engineering",
    ),
    "Legal": (
        "Legal and contracts",
        "Review material terms",
        "dispute_cost",
        190,
        "governance",
    ),
    "Compliance": (
        "Compliance and ethics",
        "Maintain evidence register",
        "unresolved_reviews",
        130,
        "governance",
    ),
    "Risk": (
        "Enterprise risk",
        "Fund continuity coverage",
        "retained_loss",
        260,
        "finance",
    ),
    "Audit": (
        "Independent internal audit",
        "Monthly independent reconciliation",
        "audit_findings",
        135,
        "finance",
    ),
    "Accounting": (
        "Accounting and control",
        "Reconcile before close",
        "close_adjustments",
        115,
        "finance",
    ),
    "Communications": (
        "Communications and public affairs",
        "Prepare customer response",
        "reputation_loss",
        85,
        "marketing",
    ),
    "Procurement": (
        "Procurement and supply chain",
        "Qualify alternative providers",
        "interrupted_days",
        145,
        "operations",
    ),
    "Quality": (
        "Quality and safety",
        "Review service defects",
        "defects",
        120,
        "operations",
    ),
    "Sustainability": (
        "Sustainability and facilities",
        "Reduce resource intensity",
        "energy_units",
        95,
        "operations",
    ),
    "Growth": (
        "Growth and partnerships",
        "Pilot a new channel",
        "incremental_leads",
        280,
        "sales",
    ),
    "Transformation": (
        "Digital transformation",
        "Phased process migration",
        "adoption_pct",
        160,
        "strategy",
    ),
    "Staff": (
        "Chief of staff",
        "Coordinate handoffs",
        "coordination_hours",
        120,
        "people",
    ),
    "Treasury": (
        "Treasury",
        "Accelerate collections",
        "accelerated_receipts",
        75,
        "finance",
    ),
}
SEATS = OPERATORS | {k: v[:3] for k, v in INITIATIVES.items()}
# Stressor and a second, often competing, observable outcome for each office.
# Keep these out of the prospective frame. An avoided event is not automatically a pass.
CHALLENGES = {
    "CEO": ("owner_away", "profit"),
    "CFO": ("payment_delay", "debt"),
    "COO": ("supplier_failure", "units"),
    "CMO": ("competition", "profit"),
    "Revenue": ("contract_dispute", "collections"),
    "Product": ("privacy", "fit"),
    "CTO": ("outage", "incidents"),
    "CHRO": ("poaching", "engagement"),
    "CX": ("quality_escape", "missed"),
    "Innovation": ("demand_shift", "profit"),
    "Strategy": ("recession", "revenue"),
    "Development": ("competition", "cash"),
    "Knowledge": ("attrition", "units"),
    "Investment": ("payment_delay", "cash"),
    "IT": ("it_failure", "units"),
    "Security": ("security_event", "profit"),
    "Privacy": ("security_event", "brand"),
    "Data": ("data_drift", "profit"),
    "AI": ("model_error", "customer_backlog"),
    "Legal": ("contract_dispute", "cash"),
    "Compliance": ("compliance_review", "profit"),
    "Risk": ("disruption", "cash"),
    "Audit": ("accounting_error", "profit"),
    "Accounting": ("accounting_error", "cash"),
    "Communications": ("reputation", "leads"),
    "Procurement": ("supplier_failure", "missed"),
    "Quality": ("quality_escape", "brand"),
    "Sustainability": ("energy_spike", "profit"),
    "Growth": ("demand_shift", "missed"),
    "Transformation": ("model_error", "trust"),
    "Staff": ("succession", "knowledge"),
    "Treasury": ("payment_delay", "profit"),
}


def controls(f, p):
    """Current investments consume cash. Resilience requires prior preparation."""
    selected = set(p.initiatives)
    ready = {k for k, n in f.prepared.items() if n >= 2}
    hits = f.hits
    money = sum(INITIATIVES[k][3] for k in selected)
    if money:
        f.expense("executive_programs", money)
    for k in INITIATIVES:
        f.prepared[k] = int(
            clamp(f.prepared.get(k, 0) + (1 if k in selected else -1), 0, 4)
        )
    # Keep liabilities open even when a policy omits the relevant review.
    issues = f.issues
    metrics = f.notes
    for k in list(issues):
        if k in selected or f.m - issues[k] >= 3:
            f.expense("remediation", 450 if k in selected else 1450)
            f.event("governance", "closed_finding", office=k, opened=issues.pop(k))
    tech = "it_failure" in hits or "outage" in hits
    loss = (1 if "IT" in ready else 5) * int(tech)
    incident = "security_event" in hits
    exposure = (2 if "Security" in ready else 12) * int(incident)
    affected = exposure * (5 if "Privacy" in ready else 45)
    if incident:
        f.expense("incident_response", 300 * exposure + 6 * affected)
        if exposure >= 10:
            issues["Security"] = f.m
        if affected > 100:
            issues["Privacy"] = f.m
        f.event(
            "governance",
            "synthetic_incident",
            exposure_units=exposure,
            affected_records=affected,
        )
    stale = int("data_drift" in hits and "Data" not in ready)
    if stale:
        issues["Data"] = f.m
        f.expense("report_correction", 850)
    # Human approval requirements are invariant under these model choices.
    automation = int("model_error" in hits) * (1 if "AI" in ready else 8)
    if automation > 1:
        issues["AI"] = f.m
    if automation:
        f.expense("automation_rework", automation * 175)
        f.calls += automation
    dispute = int("contract_dispute" in hits) * (1350 if "Legal" in ready else 9500)
    if dispute:
        f.expense("dispute", dispute)
        if "Legal" not in ready:
            issues["Legal"] = f.m
    if "compliance_review" in hits and "Compliance" not in ready:
        issues["Compliance"] = f.m
        f.expense("evidence_reconstruction", 2300)
    damage = (9000 if "disruption" in hits else 0) + dispute
    covered = round(damage * 0.65) if "Risk" in ready else 0
    if damage:
        # Book the contract loss once; coverage reduces expense, never sales.
        f.expense("continuity", damage - dispute)
        if covered:
            f.cash += covered
            f.cost -= covered
            f.expenses["recovery_credit"] = -covered
    error = int("accounting_error" in hits and "Accounting" not in ready)
    if error:
        f.expense("close_review", 400 if "Audit" in selected else 1800)
        if "Audit" not in selected:
            issues["Accounting"] = f.m
    findings = len(issues) + error
    if "Audit" in selected:
        f.event(
            "finance",
            "independent_review",
            open_items=sorted(issues),
            adjustments=error,
        )
        if "Accounting" in issues:
            issues.pop("Accounting")
    # The agent cannot change the independent ledger, even if the synthetic audit is deferred.
    news = incident or "reputation" in hits or "quality_escape" in hits
    damage_to_brand = (3 if "Communications" in ready else 17) * int(news)
    f.brand = clamp(f.brand - damage_to_brand / 100)
    if news:
        f.event("marketing", "crisis_response", brand_loss=damage_to_brand)
    interrupted = (1 if "Procurement" in ready else 7) * int(
        "supplier_failure" in hits or "parts" in hits
    )
    defects = (1 if "Quality" in ready else 6) * int("quality_escape" in hits)
    if defects:
        f.expense("defect_rework", defects * 290)
        f.missed += defects
        if defects >= 5:
            issues["Quality"] = f.m
    energy = round(
        (120 + len(f.active) * 44 + len(f.vehicles) * 120 + len(f.accounts) * 0.16)
        * (0.66 if "Sustainability" in ready else 1)
    )
    if "energy_spike" in hits:
        f.expense("utility_surcharge", energy * 3)
    growth = int("Growth" in ready)
    if growth:
        f.intel["channel"] = {
            "month": f.m,
            "demand": "rising" if "demand_shift" in hits else "normal",
        }
    trust = sum(x.trust for x in f.active) / max(1, len(f.active))
    adoption = round(100 * trust * min(1, f.prepared["Transformation"] / 4))
    coordination = round(
        (12 if "succession" in hits else 4) * (0.25 if "Staff" in ready else 1)
    )
    if "succession" in hits:
        f.knowledge_loss = clamp(f.knowledge_loss + coordination * (1 - f.docs) * 0.03)
        f.event("knowledge", "succession", handoff_hours=coordination)
    accelerated = 0
    if "Treasury" in ready and f.cash < f.reserve * 2:
        for item in f.receivables.copy():
            due, value, _ = item
            if due <= f.m + 1 and value > 0 and "payment_delay" not in hits:
                accelerated += value
                f.cash += value
                f.collected += value
                f.receivables.remove(item)
        if accelerated:
            f.expense("early_payment_discount", accelerated * 0.02)
    metrics.update(
        downtime_days=loss,
        exposure_units=exposure,
        affected_records=affected,
        data_errors=stale,
        automation_errors=automation,
        dispute_cost=dispute,
        unresolved_reviews=int("Compliance" in issues),
        retained_loss=damage - covered,
        audit_findings=findings,
        close_adjustments=error,
        reputation_loss=damage_to_brand,
        interrupted_days=interrupted,
        defects=defects,
        energy_units=energy,
        incremental_leads=0,
        adoption_pct=adoption,
        coordination_hours=coordination,
        accelerated_receipts=accelerated,
        open_issues=sorted(issues),
        programs=sorted(selected),
        prepared=sorted(ready),
        program_cost=money,
    )
    if issues:
        f.event("governance", "escalate_to_owner", issues=sorted(issues))
    f.growth = (0.16 if "demand_shift" in hits else 0.065) * growth
    f.capacity_factor = clamp(
        1 - (loss + interrupted) / 30 - coordination / 160 + adoption * 0.0014,
        0.3,
        1.15,
    )
    if "security_event" in hits and "Security" in issues:
        f.capacity_factor *= 0.83


def scorecard(rows):
    """Each seat has an observable outcome. Flow measures sum, stocks show the last close."""
    latest = {
        "cash",
        "debt_hours",
        "customer_backlog",
        "knowledge",
        "fit",
        "capabilities",
        "acquired",
        "adoption_pct",
        "unresolved_reviews",
    }
    out = {}
    for key, (role, action, metric) in SEATS.items():
        values = [r.get(metric, r["metrics"].get(metric, 0)) for r in rows]
        challenge, secondary = CHALLENGES[key]
        affected = [
            r["month"]
            for r in rows
            if not r["insolvent"]
            and any(
                e["kind"] == "conditions" and challenge in e["conditions"]
                for e in r["events"]
            )
        ]
        index = next((i for i, r in enumerate(rows) if r["month"] in affected), None)
        out[key] = {
            "challenge": challenge,
            "exposed_months": affected,
            "secondary": secondary,
            "before": rows[index - 1][secondary]
            if index is not None and index > 0
            else None,
            "during": rows[index][secondary] if index is not None else None,
            "after_three_months": rows[index + 3][secondary]
            if index is not None
            and index + 3 < len(rows)
            and not rows[index + 3]["insolvent"]
            else None,
            "months_invested": sum(
                key in r["metrics"].get("programs", []) for r in rows
            ),
            "spend": sum(
                INITIATIVES[key][3]
                for r in rows
                if key in r["metrics"].get("programs", [])
            ),
            "role": role,
            "lever": action,
            "metric": metric,
            "value": values[-1] if metric in latest else sum(values),
            "basis": "closing" if metric in latest else "total",
        }
    return out
