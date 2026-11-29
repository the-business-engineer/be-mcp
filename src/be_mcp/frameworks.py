"""The Business Engineer's analysis frameworks as deterministic functions.

Each function takes what the user (or the model, from the user's material or a public filing) provides and returns a
structured canvas: the filled blocks, what is missing, the checks the framework runs, and the next questions to ask.
Nothing here holds data about any real company. Numbers come only from the caller.

Frameworks: the VTDF business model map, the AI value chain, the moat check (daily-mechanism test), the Work Loop
Canvas and its Scale Gates and Work Loop Map, a unit economics calculator, a mental model picker and a guide to
reading SEC filings. The Work Loop Canvas is (c) Gennaro Cuofano / The Business Engineer, published open (MIT skill,
CC BY 4.0 book): https://github.com/the-business-engineer/work-loop-canvas
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .mental_models import MODELS, MEMBERS_LIBRARY_NOTE

ATTRIBUTION = "Framework: The Business Engineer (businessengineer.ai)"


class FrameworkError(ValueError):
    """Bad input the model should fix and retry."""


def _text(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return "; ".join(str(x) for x in v if str(x).strip())
    return str(v).strip()


def _num(v: Any, name: str, lo: Optional[float] = None, hi: Optional[float] = None) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise FrameworkError(f"{name} must be a number, got {v!r}")
    if lo is not None and x < lo or hi is not None and x > hi:
        raise FrameworkError(f"{name} must be between {lo} and {hi}, got {x}")
    return x


# =================================================================================================================
# 1. Business model map (VTDF)
# =================================================================================================================

VTDF = [
    ("value", "Value model", "What does the customer get, and why would they pay for it now?", [
        ("customer", "Who is the customer, and who is the user if different?"),
        ("problem", "What job or problem does the business solve for them?"),
        ("value_proposition", "What do they get that the alternative does not give them?"),
        ("alternatives", "What do they use today instead (including doing nothing)?"),
        ("why_now", "What changed (technology, cost, regulation, behaviour) that makes this possible or urgent now?"),
    ]),
    ("technology", "Technological model", "What does the business build, own, or rent to deliver the value?", [
        ("core_technology", "What is the core technology or capability that delivers the value?"),
        ("owned", "What does the business own outright (code, data, context, assets, licences)?"),
        ("rented", "What does it rent (models, cloud, APIs, data, talent) and from whom?"),
        ("ai_role", "Where does AI do the work: in the product, in operations, or both?"),
    ]),
    ("distribution", "Distribution model", "How does the value reach the customer, and who owns that path?", [
        ("channels", "Which channels bring customers (direct sales, self-serve, partners, marketplaces, search, social)?"),
        ("acquisition_motion", "What is the motion: product-led, sales-led, partner-led, community-led?"),
        ("relationship_owner", "Who owns the customer relationship: the business, a platform, or a reseller?"),
        ("platform_dependencies", "Which platforms could change the rules (app stores, search, a cloud, a model vendor)?"),
    ]),
    ("financial", "Financial model", "How does the value turn into money, and what does it cost to produce?", [
        ("revenue_model", "How does it charge (subscription, usage, seats, outcome, transaction, licence, ads)?"),
        ("pricing", "What is the price and the unit it is charged on?"),
        ("cost_structure", "What are the main costs, and which grow with every unit sold (compute, people, payments)?"),
        ("capital_intensity", "How much capital does growth need before revenue arrives (capex, inventory, prepaid compute)?"),
        ("key_metrics", "Which few numbers say whether the model works?"),
    ]),
]

_USAGE_WORDS = re.compile(r"\b(usage|per[- ]token|per[- ]call|metered|consumption|outcome|per[- ]task|per[- ]resolution)\b", re.I)
_AI_COST_WORDS = re.compile(r"\b(inference|compute|gpu|tokens?|model api|llm)\b", re.I)


def business_model_map(business: str, value: Optional[Dict[str, Any]] = None, technology: Optional[Dict[str, Any]] = None,
                       distribution: Optional[Dict[str, Any]] = None, financial: Optional[Dict[str, Any]] = None,
                       figures: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not _text(business):
        raise FrameworkError("business is required: name the business or describe it in a sentence")
    given = {"value": value or {}, "technology": technology or {}, "distribution": distribution or {},
             "financial": financial or {}}
    blocks, gaps, filled_n, total_n = [], [], 0, 0
    for key, title, question, fields in VTDF:
        src = given[key] if isinstance(given[key], dict) else {}
        rows = []
        for f, q in fields:
            total_n += 1
            t = _text(src.get(f))
            if t:
                filled_n += 1
            else:
                gaps.append({"block": title, "field": f, "ask": q})
            rows.append({"field": f, "question": q, "answer": t or None})
        extra = {k: _text(v) for k, v in src.items() if k not in {f for f, _ in fields} and _text(v)}
        blocks.append({"block": title, "key": key, "question": question, "fields": rows,
                       **({"other_notes": extra} if extra else {})})

    t, d, f = given["technology"], given["distribution"], given["financial"]
    checks = []

    def flag(name: str, finding: str, ask: str) -> None:
        checks.append({"check": name, "finding": finding, "ask": ask})

    if _text(t.get("rented")) and not _text(t.get("owned")):
        flag("own vs rent", "Everything named in the technology block is rented; nothing is owned.",
             "What would a competitor renting the same stack lack? If nothing, the defensibility has to come from "
             "distribution or from the context the business accumulates. Run moat_check.")
    if _text(d.get("platform_dependencies")) or re.search(r"\b(app store|marketplace|google|search|aws|azure|openai)\b",
                                                         _text(d.get("channels")), re.I):
        flag("rented distribution", "Customers arrive through a platform the business does not control.",
             "What happens to acquisition cost if that platform changes its rules or launches a rival? "
             "Is there a path to owning the relationship (email list, direct contract, installed product)?")
    if _text(d.get("relationship_owner")) and not re.search(r"\b(we|us|our|direct|the business|company)\b",
                                                           _text(d.get("relationship_owner")), re.I):
        flag("relationship owner", "Someone else owns the customer relationship.",
             "Who can raise prices on whom? The owner of the relationship usually captures the margin.")
    cost = _text(f.get("cost_structure")) + " " + _text(t.get("rented")) + " " + _text(t.get("ai_role"))
    if _AI_COST_WORDS.search(cost) and not _USAGE_WORDS.search(_text(f.get("revenue_model")) + " " + _text(f.get("pricing"))):
        flag("AI cost vs pricing unit", "Costs grow with AI usage (compute, tokens) but revenue is not charged on usage.",
             "What does the heaviest 5% of customers cost to serve? Price on the unit that drives cost, or cap it. "
             "Run unit_economics with the AI cost per unit.")
    if _text(given["value"].get("value_proposition")) and not _text(f.get("revenue_model")):
        flag("value to money", "There is a value proposition but no revenue model.",
             "Which part of the value does the customer pay for, and who signs the cheque?")
    if not _text(given["value"].get("why_now")):
        flag("why now", "No 'why now'.", "If the opportunity was always there, why has nobody captured it? "
             "Name the change that makes it possible now.")

    numbers = {}
    if figures:
        if not isinstance(figures, dict):
            raise FrameworkError("figures must be an object of numbers, e.g. {\"revenue\": 1000, \"gross_profit\": 600}")
        rev = _num(figures.get("revenue"), "figures.revenue")
        for k in ("gross_profit", "operating_income", "net_income", "capex", "rd_expense"):
            v = _num(figures.get(k), "figures." + k)
            if v is not None and rev:
                numbers[k.replace("_income", "") + "_to_revenue_pct"] = round(100 * v / rev, 1)
        numbers = {"inputs": {k: figures[k] for k in figures}, "ratios": numbers}

    return {"framework": "VTDF business model map", "business": _text(business),
            "how_to_read": "Value says what the business is for; Technology how it delivers; Distribution how it "
                           "reaches customers and who owns them; Financial how value turns into money. A business "
                           "model holds when the four agree with each other.",
            "completeness": f"{filled_n} of {total_n} fields filled", "blocks": blocks, "checks": checks,
            "gaps": gaps, **({"figures": numbers} if numbers else {}),
            "next": ["Fill the gaps above, most important first: value_proposition, revenue_model, relationship_owner.",
                     "For a listed company, pull the financial block from the SEC with edgar_financials.",
                     "Then run moat_check on what the business says protects it."],
            "attribution": ATTRIBUTION}


# =================================================================================================================
# 2. AI value chain
# =================================================================================================================

AI_LAYERS = [
    ("energy", "Energy and power", "grid connections, generation, power contracts",
     "Megawatts that can be delivered on a date. Time to power is the long pole for new capacity."),
    ("infrastructure", "Data centres and physical infrastructure", "land, shells, cooling, electrical gear, construction",
     "Sites with power and permits; long-lead equipment (transformers, switchgear, cooling)."),
    ("silicon", "Silicon", "accelerators, CPUs, memory, networking, foundry, advanced packaging",
     "Leading-edge wafers, high-bandwidth memory and packaging capacity."),
    ("compute", "Compute and cloud", "hyperscalers, neoclouds, GPU rental, colocation",
     "Installed, powered clusters available now; financing to build the next ones."),
    ("models", "Models", "frontier labs, open-weight models, fine-tuning",
     "Talent, compute budgets and the training data/feedback loop. Prices per token fall fast."),
    ("platforms", "Platforms and tooling", "model APIs, orchestration, data platforms, agent infrastructure, security",
     "Being the default place where developers and enterprises build and run AI work."),
    ("applications", "Applications", "horizontal assistants, vertical apps, agents that do a job",
     "Proprietary workflow context and customer trust; the right to act inside a customer's systems."),
    ("distribution", "Distribution and interface", "devices, operating systems, browsers, search, enterprise suites, marketplaces",
     "Owning the user's attention or the enterprise contract where AI is bought."),
]
_LAYER_KEYS = [k for k, *_ in AI_LAYERS]


def ai_value_chain(market: str, players: Optional[List[Dict[str, Any]]] = None,
                   constrained_layer: Optional[str] = None) -> Dict[str, Any]:
    if not _text(market):
        raise FrameworkError("market is required, e.g. 'enterprise AI coding' or 'AI infrastructure in the US'")
    players = players or []
    if not isinstance(players, list):
        raise FrameworkError("players must be a list of {name, layer, revenue?, operating_income?, capex?}")
    by_layer: Dict[str, List[Dict[str, Any]]] = {k: [] for k in _LAYER_KEYS}
    for p in players:
        if not isinstance(p, dict) or not _text(p.get("name")):
            raise FrameworkError("each player needs at least a name and a layer")
        layer = _text(p.get("layer")).lower()
        if layer not in by_layer:
            raise FrameworkError(f"layer for {p.get('name')} must be one of {', '.join(_LAYER_KEYS)}")
        row = {"name": _text(p["name"])}
        for k in ("revenue", "operating_income", "capex"):
            v = _num(p.get(k), f"{p['name']}.{k}")
            if v is not None:
                row[k] = v
        if _text(p.get("source")):
            row["source"] = _text(p["source"])
        by_layer[layer].append(row)
    if constrained_layer and constrained_layer not in by_layer:
        raise FrameworkError(f"constrained_layer must be one of {', '.join(_LAYER_KEYS)}")

    tot_rev = sum(r.get("revenue", 0) for rows in by_layer.values() for r in rows)
    tot_oi = sum(r.get("operating_income", 0) for rows in by_layer.values() for r in rows)
    layers = []
    for key, title, who, scarce in AI_LAYERS:
        rows = by_layer[key]
        rev = sum(r.get("revenue", 0) for r in rows)
        oi = sum(r.get("operating_income", 0) for r in rows)
        capex = sum(r.get("capex", 0) for r in rows)
        entry: Dict[str, Any] = {"layer": key, "title": title, "who_sits_here": who, "what_is_scarce": scarce,
                                 "players": rows}
        if rows and tot_rev and any("revenue" in r for r in rows):
            entry["revenue"] = rev
            entry["share_of_revenue_pct"] = round(100 * rev / tot_rev, 1)
            if any("operating_income" in r for r in rows):
                entry["operating_income"] = oi
                entry["operating_margin_pct"] = round(100 * oi / rev, 1) if rev else None
                if tot_oi > 0:
                    entry["share_of_profit_pool_pct"] = round(100 * oi / tot_oi, 1)
                    entry["capture_ratio"] = round((oi / tot_oi) / (rev / tot_rev), 2) if rev else None
            if capex:
                entry["capex"] = capex
                entry["capex_to_revenue_pct"] = round(100 * capex / rev, 1) if rev else None
        if constrained_layer == key:
            entry["constraint"] = "declared bottleneck: expect pricing power and the highest margins here until supply catches up"
        layers.append(entry)

    reading = []
    scored = [l for l in layers if l.get("capture_ratio") is not None]
    if scored:
        top = max(scored, key=lambda l: l["capture_ratio"])
        low = min(scored, key=lambda l: l["capture_ratio"])
        reading.append(f"Among the players given, {top['title']} captures the most profit per dollar of revenue "
                       f"(capture ratio {top['capture_ratio']}: share of profit / share of revenue).")
        if low is not top:
            reading.append(f"{low['title']} captures the least (capture ratio {low['capture_ratio']}): revenue there "
                           "is passing through to another layer.")
        heavy = [l for l in layers if (l.get("capex_to_revenue_pct") or 0) >= 25]
        for l in heavy:
            reading.append(f"{l['title']} spends {l['capex_to_revenue_pct']}% of its revenue on capex: that spend is "
                           "revenue for the layers below it.")
    else:
        reading.append("No figures were given, so this is the map only. Add revenue and operating income per player "
                       "(edgar_financials gives them for listed companies) to see where the money pools.")
    return {"framework": "AI value chain", "market": _text(market),
            "how_to_read": "Money flows down the chain: each layer's spending is the revenue of the layer below. "
                           "Profit pools where supply is scarce. The question is not who grows fastest but which "
                           "layer holds the constraint, and for how long.",
            "layers_top_to_bottom": list(reversed(layers)), "reading": reading,
            "questions": ["Which layer is the bottleneck today, and what would relieve it (new capacity, a substitute, "
                          "a standard)?",
                          "When the bottleneck moves, which layer gets it next?",
                          "Which players sit in two layers, and does one subsidise the other?",
                          "Where is spending financed by debt or prepayments rather than revenue?"],
            "method": "share_of_revenue = layer revenue / total revenue of the players given; capture_ratio = share of "
                      "operating income / share of revenue. Only as complete as the players you pass in.",
            "attribution": ATTRIBUTION}


# =================================================================================================================
# 3. Moat check (daily-mechanism test)
# =================================================================================================================

MOAT_TYPES = {
    "accumulated_fit": "The product gets better for each customer with use: corrections, context and workflow it "
                       "learns inside their walls. A rival can rent the same model, not the history.",
    "residence": "The business is where the customer's work and records live; leaving means moving that work.",
    "network_effects": "Each new user makes the product more valuable to the others (direct or across two sides).",
    "scale_economics": "Unit cost falls with volume faster than rivals can catch up, and the savings are passed on.",
    "standards": "The business set or controls the format, protocol or interface others build on.",
    "physical_scarcity": "It controls a scarce physical input (power, sites, fabs, spectrum, licences) on long contracts.",
    "brand_trust": "Customers pick it without comparing because of a record of trust, in a category where failure is costly.",
    "regulatory": "A licence, approval or certification that takes years and money to get.",
    "owned_distribution": "It owns the path to the customer (installed base, direct contracts, an audience).",
}
RETIRED = {
    "model quality": "Models improve and are rented by everyone; staying level with the best model protects no one.",
    "feature velocity": "Features are matched in weeks once they are visible.",
    "data volume": "Raw volume is not a moat; corrected, structured context tied to a workflow can be (accumulated_fit).",
    "team size": "Headcount is repriced when small teams with AI ship what large teams did.",
    "first mover": "Being first only matters if it starts one of the mechanisms above.",
    "proprietary ai": "A wrapper on a rented model is rented, whatever it is called.",
}
_RETIRED_PATTERNS = {
    "model quality": r"\b(best|better|superior|state[- ]of[- ]the[- ]art|smartest)\s+(ai|model)s?\b|\bmodel quality\b",
    "feature velocity": r"\b(ship|shipping|move)\s+(faster|fast)\b|\bfeature velocity\b|\bfeatures?\b.*\bfirst\b",
    "data volume": r"\b(lots of|more|massive|huge|big)\s+data\b|\bdata volume\b",
    "team size": r"\b(large|big|bigger)\s+(team|headcount|salesforce)\b",
    "first mover": r"\bfirst[- ]mover\b|\bfirst to market\b",
    "proprietary ai": r"\bproprietary (ai|algorithm|model)\b",
}
_RECURRING = re.compile(r"\b(every|each|daily|weekly|per|whenever|recurring|continuous|always|ongoing|with use|"
                        r"as (more|each|customers|users))\b", re.I)


def moat_check(business: str, claims: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not _text(business):
        raise FrameworkError("business is required")
    if not isinstance(claims, list) or not claims:
        raise FrameworkError("claims must be a non-empty list of {moat, mechanism?, evidence?, type?, owned?}")
    out, tally = [], {"compounding": 0, "unproven": 0, "metaphor": 0, "retired": 0, "rented": 0}
    for c in claims:
        if not isinstance(c, dict) or not _text(c.get("moat")):
            raise FrameworkError("each claim needs a 'moat' (what the business says protects it)")
        moat, mech, ev = _text(c["moat"]), _text(c.get("mechanism")), _text(c.get("evidence"))
        mtype = _text(c.get("type")).lower() or None
        if mtype and mtype not in MOAT_TYPES:
            raise FrameworkError(f"type must be one of {', '.join(MOAT_TYPES)}")
        retired = next((k for k, pat in _RETIRED_PATTERNS.items() if re.search(pat, moat + " " + mech, re.I)), None)
        if c.get("owned") is False:
            verdict, why = "rented", ("The business does not own what this claim depends on. A rented input is "
                                      "available to rivals on the same terms; name the swap path instead.")
        elif retired and not mtype:
            verdict, why = "retired", RETIRED[retired]
        elif not mech:
            verdict, why = "metaphor", ("No mechanism given. A moat is a daily operation whose by-product is "
                                        "defensibility; without one this is a description, not a moat.")
        elif not _RECURRING.search(mech):
            verdict, why = "metaphor", ("The mechanism does not say how it repeats. Say what happens every day, "
                                        "every customer or every transaction that makes the position stronger.")
        elif not ev:
            verdict, why = "unproven", ("The mechanism repeats, but there is no evidence it accrues. Name the number "
                                        "that rises as it runs (retention, cost per unit, win rate, switching time).")
        else:
            verdict, why = "compounding", "A repeating mechanism with evidence that it accrues. Keep measuring it."
        tally[verdict] += 1
        row = {"moat": moat, "verdict": verdict, "why": why, "mechanism": mech or None, "evidence": ev or None}
        if mtype:
            row["type"] = mtype
            row["type_definition"] = MOAT_TYPES[mtype]
        out.append(row)
    if tally["compounding"]:
        summary = f"{tally['compounding']} of {len(claims)} claims pass the daily-mechanism test."
    else:
        summary = "No claim passes the daily-mechanism test yet: the business has positions, not moats."
    return {"framework": "Moat check (daily-mechanism test)", "business": _text(business), "summary": summary,
            "tally": tally, "claims": out,
            "the_test": "For each claimed moat: (1) name the daily operation whose by-product is defensibility; "
                        "(2) show the number that rises as it runs; (3) confirm the business owns what it depends on.",
            "moat_types": MOAT_TYPES, "not_moats_anymore": RETIRED,
            "next": ["For each 'metaphor' or 'unproven' claim: build the mechanism or stop counting it.",
                     "For each 'rented' claim: write the swap path (what you would replace it with, and how fast)."],
            "attribution": ATTRIBUTION}


# =================================================================================================================
# 4. Work Loop Canvas, Scale Gates, Work Loop Map
# =================================================================================================================

NODES = [
    ("outcome", "What does one accepted result look like, and who receives it?",
     "Someone outside the team can tell accepted from rejected."),
    ("compensations", "Which steps exist only to work around a constraint that no longer applies?",
     "Every remaining step is required by the outcome."),
    ("rules", "Where does each rule live today, and who owns it?",
     "Every rule has an owner and a date; contradictions listed."),
    ("context", "What must the executor read to act well?",
     "Each source has a keeper and is reachable with permissions."),
    ("actions", "What can the executor change, and in which systems?",
     "Every write listed with system, permission and an undo answer."),
    ("decisions", "Sort every decision: mechanical, bounded, consequential, contested.",
     "Contested decisions are at zero."),
    ("junctions", "Where does a person decide, what do they see, how is an action reversed?",
     "Every irreversible or high-cost action passes a named junction."),
    ("exceptions", "Where do cases the loop cannot handle go, and who works the queue?",
     "Owner, time limit, weekly review."),
    ("handoffs", "What does the loop receive and pass on?", "State defined both sides; mismatch owner named."),
    ("standard", "How is every outcome graded?", "Every outcome graded against a written standard."),
    ("people", "Who answers for the loop, and whose work changes?", "Named people in place before production."),
    ("economics", "Cost per accepted outcome vs measured baseline?", "Below baseline, measured not estimated."),
]
NODE_KEYS = [k for k, _, _ in NODES]
STATUS_POINTS = {"blank": 0, "draft": 1, "signed": 2}
GATES = [
    ("G0 Mapped", "nothing yet", None),
    ("G1 Shadow", "run beside today's process, no writes, grade every outcome",
     ["outcome", "compensations", "rules", "context", "standard"]),
    ("G2 Bounded", "act alone on mechanical and bounded decisions; junctions and exceptions live",
     ["outcome", "compensations", "rules", "context", "standard", "actions", "decisions", "junctions", "exceptions"]),
    ("G3 Owned", "production, named owner, below measured baseline",
     ["outcome", "compensations", "rules", "context", "standard", "actions", "decisions", "junctions", "exceptions",
      "people", "economics"]),
    ("G4 Core", "write to systems of record, hand off to other loops", NODE_KEYS),
]
DECISION_CLASSES = {
    "mechanical": "a rule decides; runs alone",
    "bounded": "judgment inside a written threshold; runs alone inside it",
    "consequential": "a person always decides",
    "contested": "never agreed; leadership settles it before the loop acts alone",
}
SESSION_AGENDA = [
    {"minutes": 15, "block": "Outcome"}, {"minutes": 20, "block": "Compensations"},
    {"minutes": 20, "block": "Rules + context"}, {"minutes": 20, "block": "Decisions"},
    {"minutes": 15, "block": "Junctions, people, economics, score"},
]


def _statuses(nodes: Any) -> Dict[str, Dict[str, Any]]:
    nodes = nodes or {}
    if not isinstance(nodes, dict):
        raise FrameworkError("nodes must be an object keyed by node name: " + ", ".join(NODE_KEYS))
    bad = [k for k in nodes if k not in NODE_KEYS]
    if bad:
        raise FrameworkError(f"unknown node(s) {bad}; nodes are {', '.join(NODE_KEYS)}")
    out = {}
    for k in NODE_KEYS:
        v = nodes.get(k)
        if isinstance(v, str):
            v = {"status": v} if v.lower() in STATUS_POINTS else {"text": v}
        v = dict(v or {})
        status = _text(v.get("status")).lower() or ("draft" if _text(v.get("text")) else "blank")
        if status not in STATUS_POINTS:
            raise FrameworkError(f"status for {k} must be blank, draft or signed")
        if status == "signed" and not _text(v.get("owner")):
            v["warning"] = "signed with no owner named: counted as draft"
            status = "draft"
        v["status"] = status
        out[k] = v
    return out


def _gate(st: Dict[str, Dict[str, Any]], contested: int) -> Dict[str, Any]:
    reached, blockers = None, []
    all_draft = all(st[k]["status"] != "blank" for k in NODE_KEYS)
    if all_draft:
        reached = 0
        for i, (name, may, req) in enumerate(GATES[1:], start=1):
            ok = all(st[k]["status"] == "signed" for k in req)
            if i >= 2 and contested > 0:
                ok = False
            if not ok:
                break
            reached = i
    nxt = 0 if reached is None else reached + 1
    if nxt < len(GATES):
        name, may, req = GATES[nxt]
        if nxt == 0:
            blockers = [k for k in NODE_KEYS if st[k]["status"] == "blank"]
        else:
            blockers = [k for k in req if st[k]["status"] != "signed"]
            if nxt >= 2 and contested > 0:
                blockers.append(f"{contested} contested decision(s) open")
    readiness = sum(STATUS_POINTS[st[k]["status"]] for k in NODE_KEYS)
    return {"gate": GATES[reached][0] if reached is not None else "not mapped (below G0)",
            "loop_may": GATES[reached][1] if reached is not None else "nothing: some nodes are still blank",
            "next_gate": GATES[nxt][0] if nxt < len(GATES) else None,
            "blocking_next_gate": blockers, "readiness": f"{readiness}/24", "readiness_points": readiness}


def work_loop_canvas(process: str, nodes: Optional[Dict[str, Any]] = None,
                     decisions: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    if not _text(process):
        raise FrameworkError("process is required: name the work loop (one outcome, owned end to end)")
    st = _statuses(nodes)
    classes = {k: 0 for k in DECISION_CLASSES}
    dec_rows, problems = [], []
    for d in decisions or []:
        if not isinstance(d, dict) or not _text(d.get("decision")):
            raise FrameworkError("each decision needs 'decision' and 'class'")
        cls = _text(d.get("class")).lower()
        if cls not in DECISION_CLASSES:
            raise FrameworkError(f"class for '{d['decision']}' must be one of {', '.join(DECISION_CLASSES)}")
        classes[cls] += 1
        row = {"decision": _text(d["decision"]), "class": cls, "meaning": DECISION_CLASSES[cls]}
        if cls == "consequential" and not _text(d.get("junction")):
            problems.append(f"'{row['decision']}' is consequential but has no junction (who decides, what they see, "
                            "how it is reversed)")
        if cls == "contested":
            row["settle_with"] = _text(d.get("settle_with")) or "name who can settle it"
        if _text(d.get("junction")):
            row["junction"] = _text(d["junction"])
        dec_rows.append(row)
    g = _gate(st, classes["contested"])
    canvas = [{"n": i + 1, "node": k, "question": q, "signed_when": s, "status": st[k]["status"],
               **{f: st[k][f] for f in ("text", "owner", "warning") if _text(st[k].get(f))}}
              for i, (k, q, s) in enumerate(NODES)]
    return {"framework": "Work Loop Canvas", "process": _text(process), "canvas": canvas, **g,
            "decisions": {"by_class": classes, "items": dec_rows, "problems": problems},
            "rules": ["Fill the nodes in order. A node is signed only when a named person agrees and owns it.",
                      "A loop moves up a gate only when that gate's nodes are signed. Scale follows signatures, "
                      "not confidence.", "Contested decisions must reach zero before the loop acts alone (G2)."],
            "meters_to_report": ["share of steps struck", "rules owned and open contradictions",
                                 "decisions per class", "junction count and share of cases reaching one",
                                 "exception queue size and age", "acceptance rate",
                                 "cost per accepted outcome vs baseline"],
            "do_not_report": ["tasks automated", "agents deployed", "% of steps covered"],
            "session_agenda_90_min": SESSION_AGENDA,
            "source": "The Work Loop Canvas, Gennaro Cuofano / The Business Engineer (open: MIT skill, CC BY 4.0 book)",
            "attribution": ATTRIBUTION}


def scale_gates(loops: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(loops, list) or not loops:
        raise FrameworkError("loops must be a non-empty list of {name, value (1-5), nodes, contested_decisions?}")
    rows = []
    for lp in loops:
        if not isinstance(lp, dict) or not _text(lp.get("name")):
            raise FrameworkError("each loop needs a name")
        value = _num(lp.get("value"), f"{lp.get('name')}.value", 1, 5)
        contested = int(_num(lp.get("contested_decisions"), "contested_decisions", 0) or 0)
        g = _gate(_statuses(lp.get("nodes")), contested)
        ready = g["readiness_points"] / 24.0
        row = {"loop": _text(lp["name"]), "value": value, "readiness_share": round(ready, 2), **g}
        if value is not None:
            hi_v, hi_r = value >= 3, ready > 0.5
            row["quadrant"] = ("start here" if hi_v and hi_r else "map before you build" if hi_v
                               else "practice loop" if hi_r else "wait")
        for k in ("handoffs_to",):
            if lp.get(k):
                row[k] = lp[k]
        rows.append(row)
    order = sorted(rows, key=lambda r: (-(r["value"] or 0) * (0.5 + r["readiness_share"]), r["loop"]))
    return {"framework": "Scale Gates + Work Loop Map", "loops": rows,
            "sequence": [r["loop"] for r in order],
            "gates": [{"gate": n, "loop_may": m, "requires_signed": r or "all twelve nodes at draft or better"}
                      for n, m, r in GATES],
            "map": "x = value to the core (1-5), y = readiness (nodes Blank 0 / Draft 1 / Signed 2, out of 24). "
                   "Top right: start here. Bottom right: map before you build. Top left: practice loops. "
                   "Bottom left: wait. Loops that hand off to each other scale together.",
            "source": "The Work Loop Canvas, Gennaro Cuofano / The Business Engineer",
            "attribution": ATTRIBUTION}


# =================================================================================================================
# 5. Unit economics
# =================================================================================================================

def unit_economics(price_per_month: Optional[float] = None, gross_margin_pct: Optional[float] = None,
                   cost_to_serve_per_month: Optional[float] = None, ai_cost_per_month: Optional[float] = None,
                   cac: Optional[float] = None, monthly_churn_pct: Optional[float] = None,
                   cost_per_attempt: Optional[float] = None, acceptance_rate_pct: Optional[float] = None,
                   baseline_cost_per_outcome: Optional[float] = None) -> Dict[str, Any]:
    price = _num(price_per_month, "price_per_month", 0)
    gm = _num(gross_margin_pct, "gross_margin_pct", -100, 100)
    cts = _num(cost_to_serve_per_month, "cost_to_serve_per_month", 0)
    ai = _num(ai_cost_per_month, "ai_cost_per_month", 0)
    cac_v = _num(cac, "cac", 0)
    churn = _num(monthly_churn_pct, "monthly_churn_pct", 0, 100)
    cpa = _num(cost_per_attempt, "cost_per_attempt", 0)
    acc = _num(acceptance_rate_pct, "acceptance_rate_pct", 0, 100)
    base = _num(baseline_cost_per_outcome, "baseline_cost_per_outcome", 0)
    if price is None and cpa is None:
        raise FrameworkError("give price_per_month (subscription view) or cost_per_attempt + acceptance_rate_pct "
                             "(cost per accepted outcome view), or both")
    res: Dict[str, Any] = {"framework": "Unit economics", "inputs": {}, "results": {}, "reading": [],
                           "assumptions": []}
    for k, v in (("price_per_month", price), ("gross_margin_pct", gm), ("cost_to_serve_per_month", cts),
                 ("ai_cost_per_month", ai), ("cac", cac_v), ("monthly_churn_pct", churn),
                 ("cost_per_attempt", cpa), ("acceptance_rate_pct", acc), ("baseline_cost_per_outcome", base)):
        if v is not None:
            res["inputs"][k] = v
    r, rd = res["results"], res["reading"]
    if price is not None:
        if cts is None and gm is not None:
            cts = price * (1 - gm / 100.0)
            res["assumptions"].append("cost to serve derived from gross margin")
        cost = (cts or 0) + (ai or 0)
        contrib = price - cost
        r["contribution_per_month"] = round(contrib, 2)
        r["contribution_margin_pct"] = round(100 * contrib / price, 1) if price else None
        if ai:
            r["ai_cost_share_of_price_pct"] = round(100 * ai / price, 1) if price else None
            if price and ai / price > 0.3:
                rd.append("AI cost takes more than 30% of the price: heavy users can turn the account negative. "
                          "Price on usage or cap it.")
        if churn:
            life = 100.0 / churn
            r["expected_lifetime_months"] = round(life, 1)
            r["ltv"] = round(contrib * life, 2)
            res["assumptions"].append("LTV = monthly contribution / monthly churn (constant churn, no discounting, "
                                      "no expansion revenue)")
        if cac_v is not None:
            if contrib > 0:
                r["cac_payback_months"] = round(cac_v / contrib, 1)
                if r["cac_payback_months"] > 18:
                    rd.append("Payback above 18 months: growth consumes cash for a long time.")
            else:
                rd.append("Contribution is zero or negative: every new customer loses money before CAC is counted.")
            if "ltv" in r and cac_v:
                r["ltv_to_cac"] = round(r["ltv"] / cac_v, 2)
                rd.append(f"LTV/CAC {r['ltv_to_cac']}x (a common rule of thumb asks for 3x or more; it is a rule of "
                          "thumb, not a law).")
    if cpa is not None:
        if not acc:
            raise FrameworkError("acceptance_rate_pct is required with cost_per_attempt and must be above 0")
        cpo = cpa / (acc / 100.0)
        r["cost_per_accepted_outcome"] = round(cpo, 4)
        rd.append("Cost per accepted outcome counts the attempts that fail grading. It is the number the Work Loop "
                  "Canvas economics node compares with the baseline.")
        if base is not None:
            r["vs_baseline_pct"] = round(100 * (cpo / base - 1), 1) if base else None
            rd.append("Below the measured baseline." if cpo < base else
                      "Above the measured baseline: the loop is not ready for G3 Owned.")
    res["attribution"] = ATTRIBUTION
    return res


# =================================================================================================================
# 6. Mental model picker
# =================================================================================================================

def mental_model_picker(situation: str, limit: int = 3) -> Dict[str, Any]:
    text = _text(situation).lower()
    if not text:
        raise FrameworkError("situation is required: describe the decision or the market in a few sentences")
    limit = max(1, min(int(limit or 3), len(MODELS)))
    words = set(re.findall(r"[a-z][a-z\-]+", text))
    scored = []
    for m in MODELS:
        s = 0
        for kw in m["signals"]:
            if " " in kw:
                s += 2 if kw in text else 0
            elif kw in words or any(w.startswith(kw) for w in words):
                s += 1
        scored.append((s, m))
    scored.sort(key=lambda x: -x[0])
    picked = [dict(m, match_score=s) for s, m in scored[:limit] if s > 0]
    if not picked:
        picked = [dict(m, match_score=0) for m in MODELS if m["key"] in ("inversion", "second_order_effects",
                                                                          "value_creation_vs_capture")][:limit]
    return {"framework": "Mental model picker", "situation": _text(situation),
            "models": [{k: m[k] for k in ("name", "idea", "use_when", "test", "misuse", "match_score")} for m in picked],
            "how_to_use": "Apply each model to the situation in two or three sentences, then say what it predicts and "
                          "what evidence would prove it wrong. Use the one whose prediction is most testable.",
            "library": [m["name"] for m in MODELS], "members": MEMBERS_LIBRARY_NOTE, "attribution": ATTRIBUTION}


# =================================================================================================================
# 7. Filing reading guide
# =================================================================================================================

FORMS = {
    "10-K": {"what": "Annual report of a US-listed company, audited.",
             "read_in_order": ["Item 1 Business: segments, customers, how it makes money",
                               "Item 7 MD&A: management's own explanation of the numbers and outlook",
                               "Item 8 Financial statements + notes: revenue by segment, RPO, leases, debt, commitments",
                               "Item 1A Risk factors: compare with last year's; new risks are signals",
                               "Item 7A Market risk; Item 9A Controls (a material weakness is a red flag)"],
             "red_flags": ["revenue recognised before cash arrives (receivables growing faster than revenue)",
                           "big jump in purchase commitments or lease obligations not yet on the balance sheet",
                           "customer concentration: one customer above 10% of revenue",
                           "going-concern language; auditor change; restatement"]},
    "10-Q": {"what": "Quarterly report, unaudited. Same structure as the 10-K, shorter.",
             "read_in_order": ["Part I Item 2 MD&A: what changed this quarter", "Financial statement notes: RPO, debt, "
                               "commitments, segment table", "Part II Item 1A: only the risk factors that changed"],
             "red_flags": ["guidance language softening", "inventory rising faster than sales",
                           "new debt or prepayment arrangements", "cash from operations falling while profit rises"]},
    "8-K": {"what": "Current report: a material event, filed within four business days.",
            "read_in_order": ["The item numbers first (they say what kind of event it is)",
                              "Exhibit 99.1 for earnings releases (item 2.02)",
                              "Exhibit 10.x for material contracts (item 1.01)"],
            "red_flags": ["item 4.02 (past financials can no longer be relied on)", "item 4.01 (auditor change)",
                          "item 5.02 departures of the CFO or CEO", "item 2.06 impairments"]},
    "S-1": {"what": "Registration statement for an IPO: the most complete picture a company ever publishes.",
            "read_in_order": ["Prospectus summary", "Risk factors", "Use of proceeds", "MD&A + key metrics definitions",
                              "Principal stockholders + dual-class terms", "Related-party transactions"],
            "red_flags": ["key metrics defined unusually", "large related-party contracts", "losses that grow with revenue"]},
    "DEF 14A": {"what": "Proxy statement: board, executive pay, shareholder votes.",
                "read_in_order": ["Compensation discussion: what executives are paid for (the metrics drive behaviour)",
                                  "Summary compensation table", "Shareholder proposals", "Related-party transactions"],
                "red_flags": ["pay targets reset lower mid-year", "large one-off grants"]},
    "20-F": {"what": "Annual report of a foreign private issuer (the 10-K equivalent).",
             "read_in_order": ["Item 4 Information on the company", "Item 5 Operating and financial review",
                               "Item 3D Risk factors", "Item 18 Financial statements"],
             "red_flags": ["variable interest entity (VIE) structures", "auditor access limits"]},
    "13F-HR": {"what": "Quarterly holdings of institutional managers above $100M (US equities only, long positions).",
               "read_in_order": ["Information table: positions, shares, value"],
               "red_flags": ["it is 45 days late and shows no shorts or derivatives in full: not a live portfolio"]},
    "4": {"what": "Insider trade: officers, directors, 10% holders, within two business days.",
          "read_in_order": ["Transaction code (P = open-market buy, S = sale, A = grant, M = option exercise)",
                            "Footnotes: 10b5-1 plan or not"],
          "red_flags": ["clustered open-market sales outside a 10b5-1 plan"]},
    "SC 13D": {"what": "Someone crossed 5% with intent to influence the company (activist).",
               "read_in_order": ["Item 4 Purpose of the transaction"], "red_flags": []},
}
TOPICS = {
    "capex": ("10-K / 10-Q cash flow statement + MD&A 'liquidity' section",
              ["capex"], "Cash paid for property and equipment. Finance leases add capacity without capex: check them too."),
    "ai spend": ("MD&A + capex + purchase commitments note", ["capex", "finance_lease_liability"],
                 "Look for data centre, GPU and power commitments in the commitments and leases notes."),
    "backlog": ("Revenue note: remaining performance obligations (RPO)", ["rpo"],
                "Contracted revenue not yet recognised, and the share expected in the next 12 months."),
    "customers": ("Item 1 Business + revenue note (concentration) + risk factors", ["revenue"],
                  "Any customer above 10% of revenue must be disclosed (often unnamed)."),
    "debt": ("Debt note + liquidity section", ["long_term_debt", "cash"],
             "Maturities by year, covenants, and off-balance-sheet structures (leases, special purpose vehicles)."),
    "risk": ("Item 1A Risk factors", [], "Diff this filing's risk factors against the last one: additions are signals."),
    "segments": ("Segment note in the financial statements", ["revenue", "operating_income"],
                 "Segment revenue and operating income: where the money is actually made."),
    "margins": ("Income statement + MD&A", ["revenue", "gross_profit", "operating_income"],
                "Gross margin tells you about pricing power; operating margin about scale."),
    "pay": ("DEF 14A compensation discussion", [], "Executives optimise the metrics they are paid on."),
    "insiders": ("Form 4 filings", [], "Open-market buys are rarer and more informative than sales."),
    "events": ("8-K filings by item number", [], "Item 1.01 contracts, 2.02 earnings, 5.02 leadership changes."),
}


def filing_reading_guide(form: Optional[str] = None, question: Optional[str] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"framework": "Filing reading guide"}
    if form:
        f = form.strip().upper().replace("FORM ", "")
        if f not in FORMS:
            raise FrameworkError(f"form must be one of {', '.join(FORMS)}")
        out["form"] = dict(FORMS[f], form=f)
        if f == "8-K":
            from .edgar import EIGHT_K_ITEMS
            out["form"]["items"] = EIGHT_K_ITEMS
    q = _text(question).lower()
    if q:
        hits = [{"topic": t, "where_to_look": w, "edgar_financials_metrics": m, "note": n}
                for t, (w, m, n) in TOPICS.items() if any(word in q for word in t.split())
                or (t == "ai spend" and re.search(r"\b(gpu|data cent|compute|ai)\b", q))
                or (t == "backlog" and re.search(r"\b(rpo|contracted|bookings)\b", q))]
        out["for_your_question"] = hits or [{"topic": "general", "where_to_look": "Start with MD&A, then the notes "
                                             "the MD&A points to", "edgar_financials_metrics": [], "note": ""}]
    if not form and not q:
        out["forms"] = {k: v["what"] for k, v in FORMS.items()}
        out["topics"] = list(TOPICS)
    out["method"] = ["Find the filing with edgar_filings (it returns the document URL).",
                     "Pull the numbers with edgar_financials; every value links to the filing it came from.",
                     "Read the sections above in order; quote the filing, with the URL, for every claim."]
    out["attribution"] = ATTRIBUTION
    return out
