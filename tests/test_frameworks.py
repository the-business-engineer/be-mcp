"""Framework tools: deterministic, offline, no data of their own."""
import pytest

from conftest import call


def test_business_model_map_gaps_and_checks(server):
    r, err = call(server, "business_model_map", business="AI support agent startup",
                  value={"customer": "e-commerce support teams", "value_proposition": "resolves tickets end to end"},
                  technology={"rented": "frontier model API, cloud"},
                  distribution={"channels": "Shopify app store", "relationship_owner": "Shopify"},
                  financial={"revenue_model": "per seat", "cost_structure": "model inference per ticket"},
                  figures={"revenue": 1000, "gross_profit": 550})
    assert not err
    assert r["completeness"] == "7 of 18 fields filled"
    names = {c["check"] for c in r["checks"]}
    assert {"own vs rent", "rented distribution", "relationship owner", "AI cost vs pricing unit", "why now"} <= names
    assert r["figures"]["ratios"]["gross_profit_to_revenue_pct"] == 55.0
    assert any(g["field"] == "why_now" for g in r["gaps"])


def test_business_model_map_usage_pricing_clears_ai_cost_check(server):
    r, _ = call(server, "business_model_map", business="x", technology={"owned": "workflow data"},
                financial={"revenue_model": "usage-based, per resolution", "cost_structure": "GPU inference"})
    assert "AI cost vs pricing unit" not in {c["check"] for c in r["checks"]}


def test_ai_value_chain_capture_ratio(server):
    r, err = call(server, "ai_value_chain", market="test", constrained_layer="silicon", players=[
        {"name": "Chipco", "layer": "silicon", "revenue": 200, "operating_income": 120},
        {"name": "Cloudco", "layer": "compute", "revenue": 300, "operating_income": 60, "capex": 150},
        {"name": "Appco", "layer": "applications", "revenue": 500, "operating_income": 20}])
    assert not err
    layers = {l["layer"]: l for l in r["layers_top_to_bottom"]}
    assert [l["layer"] for l in r["layers_top_to_bottom"]][0] == "distribution"
    assert layers["silicon"]["share_of_revenue_pct"] == 20.0
    assert layers["silicon"]["share_of_profit_pool_pct"] == 60.0
    assert layers["silicon"]["capture_ratio"] == 3.0
    assert layers["applications"]["capture_ratio"] == 0.2
    assert layers["compute"]["capex_to_revenue_pct"] == 50.0
    assert "constraint" in layers["silicon"]
    assert "Silicon" in r["reading"][0]


def test_ai_value_chain_map_only(server):
    r, err = call(server, "ai_value_chain", market="AI coding")
    assert not err and len(r["layers_top_to_bottom"]) == 8 and "No figures" in r["reading"][0]


def test_ai_value_chain_bad_layer(server):
    r, err = call(server, "ai_value_chain", market="x", players=[{"name": "A", "layer": "moon"}])
    assert err and "layer" in r["error"]


def test_moat_check_verdicts(server):
    r, err = call(server, "moat_check", business="x", claims=[
        {"moat": "we have the best AI model"},
        {"moat": "brand"},
        {"moat": "workflow context", "mechanism": "it is good"},
        {"moat": "corrections", "type": "accumulated_fit", "mechanism": "every correction a customer makes is reused"},
        {"moat": "corrections v2", "type": "accumulated_fit", "mechanism": "every correction is reused",
         "evidence": "net retention 130%"},
        {"moat": "model partnership", "mechanism": "each month we get early access", "owned": False}])
    assert not err
    v = [c["verdict"] for c in r["claims"]]
    assert v == ["retired", "metaphor", "metaphor", "unproven", "compounding", "rented"]
    assert r["tally"]["compounding"] == 1


def test_moat_check_requires_claims(server):
    _, err = call(server, "moat_check", business="x", claims=[])
    assert err


def test_work_loop_canvas_blank_template(server):
    r, err = call(server, "work_loop_canvas", process="invoice approval")
    assert not err
    assert [n["node"] for n in r["canvas"]][:3] == ["outcome", "compensations", "rules"]
    assert len(r["canvas"]) == 12 and r["readiness"] == "0/24"
    assert r["gate"].startswith("not mapped") and len(r["blocking_next_gate"]) == 12
    assert sum(b["minutes"] for b in r["session_agenda_90_min"]) == 90


def _all(status, owner="Ana"):
    keys = ["outcome", "compensations", "rules", "context", "actions", "decisions", "junctions", "exceptions",
            "handoffs", "standard", "people", "economics"]
    return {k: {"status": status, "owner": owner} for k in keys}


def test_work_loop_canvas_gates_and_contested(server):
    nodes = _all("draft")
    for k in ["outcome", "compensations", "rules", "context", "standard", "actions", "decisions", "junctions",
              "exceptions"]:
        nodes[k] = {"status": "signed", "owner": "Ana"}
    r, _ = call(server, "work_loop_canvas", process="claims", nodes=nodes)
    assert r["gate"] == "G2 Bounded" and r["next_gate"] == "G3 Owned"
    assert r["blocking_next_gate"] == ["people", "economics"]
    r, _ = call(server, "work_loop_canvas", process="claims", nodes=nodes, decisions=[
        {"decision": "goodwill on borderline cover", "class": "contested"},
        {"decision": "decline claim", "class": "consequential"}])
    assert r["gate"] == "G1 Shadow"
    assert "1 contested decision(s) open" in r["blocking_next_gate"]
    assert r["decisions"]["by_class"]["contested"] == 1
    assert any("no junction" in p for p in r["decisions"]["problems"])


def test_signed_without_owner_counts_as_draft(server):
    r, _ = call(server, "work_loop_canvas", process="p", nodes={"outcome": {"status": "signed"}})
    assert r["canvas"][0]["status"] == "draft" and "warning" in r["canvas"][0]


def test_work_loop_canvas_all_signed_is_g4(server):
    r, _ = call(server, "work_loop_canvas", process="p", nodes=_all("signed"))
    assert r["gate"] == "G4 Core" and r["readiness"] == "24/24" and r["next_gate"] is None


def test_work_loop_canvas_unknown_node(server):
    _, err = call(server, "work_loop_canvas", process="p", nodes={"vibes": "draft"})
    assert err


def test_scale_gates_quadrants_and_sequence(server):
    r, err = call(server, "scale_gates", loops=[
        {"name": "low", "value": 1, "nodes": {}},
        {"name": "ready", "value": 5, "nodes": _all("signed")},
        {"name": "valuable", "value": 5, "nodes": _all("draft")}])
    assert not err
    q = {l["loop"]: l["quadrant"] for l in r["loops"]}
    assert q == {"low": "wait", "ready": "start here", "valuable": "map before you build"}
    assert r["sequence"][0] == "ready"


def test_unit_economics_subscription(server):
    r, err = call(server, "unit_economics", price_per_month=100, gross_margin_pct=80, ai_cost_per_month=40,
                  cac=600, monthly_churn_pct=5)
    assert not err
    res = r["results"]
    assert res["contribution_per_month"] == 40.0
    assert res["expected_lifetime_months"] == 20.0
    assert res["ltv"] == 800.0 and res["ltv_to_cac"] == 1.33 and res["cac_payback_months"] == 15.0
    assert res["ai_cost_share_of_price_pct"] == 40.0
    assert any("30%" in x for x in r["reading"])


def test_unit_economics_cost_per_accepted_outcome(server):
    r, err = call(server, "unit_economics", cost_per_attempt=1.2, acceptance_rate_pct=80, baseline_cost_per_outcome=3.6)
    assert not err
    assert r["results"]["cost_per_accepted_outcome"] == 1.5
    assert r["results"]["vs_baseline_pct"] == -58.3


def test_unit_economics_needs_inputs(server):
    _, err = call(server, "unit_economics")
    assert err
    _, err = call(server, "unit_economics", cost_per_attempt=1)
    assert err
    _, err = call(server, "unit_economics", price_per_month="lots")
    assert err


def test_mental_model_picker(server):
    r, err = call(server, "mental_model_picker", situation="GPU shortage: power and packaging capacity are the "
                  "constraint for new data centre supply", limit=2)
    assert not err
    assert r["models"][0]["name"] == "Bottleneck shift"
    assert "811" in r["members"] and "businessengineer.ai/subscribe" in r["members"]
    assert 10 <= len(r["library"]) <= 20


def test_mental_model_picker_falls_back(server):
    r, _ = call(server, "mental_model_picker", situation="zzz qqq")
    assert r["models"] and all(m["match_score"] == 0 for m in r["models"])


def test_filing_reading_guide(server):
    r, err = call(server, "filing_reading_guide", form="8-K", question="what is the backlog and AI capex?")
    assert not err
    assert r["form"]["items"]["2.02"].startswith("Results of operations")
    topics = {t["topic"] for t in r["for_your_question"]}
    assert {"backlog", "capex", "ai spend"} <= topics
    r, _ = call(server, "filing_reading_guide")
    assert "10-K" in r["forms"]
    _, err = call(server, "filing_reading_guide", form="ZZZ")
    assert err


def test_members_stub_has_no_data(server):
    r, err = call(server, "members_live_dataset", question="Nvidia supplier deals")
    assert not err
    assert r["status"] == "coming_soon" and r["available_in_this_server"] is False
    assert r["membership"] == "https://businessengineer.ai/subscribe"
    assert set(r) <= {"status", "available_in_this_server", "message", "membership", "what_works_now",
                      "your_question", "suggestion", "_about"}


def test_framework_tools_make_no_network_calls(server, fetcher):
    call(server, "business_model_map", business="x")
    call(server, "moat_check", business="x", claims=[{"moat": "y"}])
    call(server, "work_loop_canvas", process="p")
    assert fetcher.calls == []


@pytest.mark.parametrize("bad", [{"nope": 1}, {"business": ""}])
def test_bad_arguments_are_tool_errors(server, bad):
    r, err = call(server, "business_model_map", **bad)
    assert err and "error" in r
