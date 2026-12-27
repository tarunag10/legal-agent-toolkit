"""Tests for template rendering."""

from __future__ import annotations

import pytest

from legal_agent_toolkit import DISCLAIMER
from legal_agent_toolkit.templates import (
    TemplateError,
    render_template,
    render_template_data,
    template_variables,
)

VARS = {
    "firm_name": "Example Law LLP",
    "practice_area": "commercial",
    "escalation_contact": "legal-ops lead",
}


def test_render_legal_ops_assistant():
    result = render_template("legal_ops_assistant", VARS)
    assert result["id"] == "legal_ops_assistant"
    assert result["kind"] == "system_prompt"
    assert result["version"] == "1.0.0"
    assert result["text"].startswith("You are a legal-operations assistant for Example Law LLP")
    assert "supporting the commercial team" in result["text"]
    assert "escalate to legal-ops lead" in result["text"]
    assert "{{" not in result["text"]
    assert "Not legal advice; human review required." in result["text"]
    assert result["variables_used"] == ["escalation_contact", "firm_name", "practice_area"]
    assert result["safety"] == {"not_legal_advice": True, "human_review_required": True}
    assert result["disclaimer"] == DISCLAIMER


@pytest.mark.parametrize(
    "template_id,values,expected",
    [
        ("contract_reviewer", {"playbook_name": "Sales playbook", "reviewer_role": "commercial lawyer"}, "against Sales playbook for a commercial lawyer"),
        ("tool_use_read_only", {"tool_names": "documents.read, documents.find_terms"}, "documents.read, documents.find_terms"),
        ("escalation_rules", {"escalation_contact": "duty lawyer", "sla_note": "4 business hours"}, "Escalate to duty lawyer"),
        ("refusal_and_uncertainty", {"scope_note": "commercial contracts only"}, "Scope: commercial contracts only"),
    ],
)
def test_render_each_bundled_template(template_id, values, expected):
    result = render_template(template_id, values)
    assert expected in result["text"]
    assert "{{" not in result["text"]
    assert "Not legal advice" in result["text"] or "not legal advice" in result["text"]


def test_render_is_deterministic():
    first = render_template("legal_ops_assistant", VARS)
    second = render_template("legal_ops_assistant", VARS)
    assert first == second


def test_missing_and_unused_variables():
    with pytest.raises(TemplateError) as excinfo:
        render_template("legal_ops_assistant", {"firm_name": "X"})
    assert excinfo.value.code == "variable_mismatch"
    assert any("missing: escalation_contact, practice_area" in detail for detail in excinfo.value.details)

    values = dict(VARS, extra="unused")
    with pytest.raises(TemplateError) as excinfo:
        render_template("legal_ops_assistant", values)
    assert any("unused: extra" in detail for detail in excinfo.value.details)


def test_render_requires_dict_values():
    with pytest.raises(TemplateError) as excinfo:
        render_template("legal_ops_assistant", ["not", "a", "dict"])  # type: ignore[arg-type]
    assert excinfo.value.code == "invalid_values"


def test_render_unknown_template():
    with pytest.raises(TemplateError) as excinfo:
        render_template("nope", {})
    assert excinfo.value.code == "unknown_template"


def test_render_template_data_zero_variables():
    template = {
        "id": "no_vars",
        "kind": "tool_use_pattern",
        "title": "No vars",
        "description": "No variables.",
        "version": "1.0.0",
        "variables": [],
        "body": "Read only. Not legal advice; human review required.",
        "safety": {"not_legal_advice": True, "human_review_required": True},
    }
    result = render_template_data(template)
    assert result["text"] == template["body"]
    assert result["variables_used"] == []


def test_none_value_renders_empty():
    template = {
        "id": "one_var",
        "kind": "tool_use_pattern",
        "title": "One var",
        "description": "One variable.",
        "version": "1.0.0",
        "variables": ["note"],
        "body": "Note: {{note}}. Not legal advice; human review required.",
        "safety": {"not_legal_advice": True, "human_review_required": True},
    }
    assert render_template_data(template, {"note": None})["text"].startswith("Note: .")


def test_invalid_template_data_raises():
    with pytest.raises(TemplateError) as excinfo:
        render_template_data({"id": "bad"}, {})
    assert excinfo.value.code == "invalid_template"
    assert excinfo.value.details


def test_template_variables():
    assert template_variables("legal_ops_assistant") == [
        "escalation_contact",
        "firm_name",
        "practice_area",
    ]
