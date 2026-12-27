"""Tests for template validation and the bundled library."""

from __future__ import annotations

import copy
import json

import pytest

from legal_agent_toolkit import templates
from legal_agent_toolkit.templates import (
    KINDS,
    TemplateError,
    list_templates,
    load_template,
    load_template_file,
    validate_all,
    validate_template,
    validate_template_file,
)

EXPECTED_IDS = [
    "contract_reviewer",
    "escalation_rules",
    "legal_ops_assistant",
    "refusal_and_uncertainty",
    "tool_use_read_only",
]


def base_template():
    return {
        "id": "example_prompt",
        "kind": "system_prompt",
        "title": "Example",
        "description": "An example template.",
        "version": "1.0.0",
        "variables": ["team"],
        "body": "You work for the {{team}} team. Not legal advice; human review required.",
        "safety": {"not_legal_advice": True, "human_review_required": True},
    }


def test_bundled_library_is_valid():
    listed = list_templates()
    assert [item["id"] for item in listed] == EXPECTED_IDS
    assert all(item["valid"] and item["error_count"] == 0 for item in listed)
    assert {item["kind"] for item in listed} <= set(KINDS)
    assert {"system_prompt", "tool_use_pattern", "escalation_rule"} <= {
        item["kind"] for item in listed
    }
    summary = validate_all()
    assert summary["ok"] is True
    assert summary["count"] == 5 and summary["valid"] == 5


@pytest.mark.parametrize("template_id", EXPECTED_IDS)
def test_every_bundled_template_loads_and_validates(template_id):
    template = load_template(template_id)
    report = validate_template(template)
    assert report["valid"] is True
    assert report["errors"] == []
    assert template["safety"] == {"not_legal_advice": True, "human_review_required": True}


def test_valid_base_template():
    assert validate_template(base_template())["valid"] is True


def test_non_object_template():
    report = validate_template([])
    assert report["valid"] is False
    assert report["errors"] == ["template: must be a JSON object"]


def test_field_errors_are_specific():
    template = base_template()
    template.update(
        {
            "id": "Bad Id",
            "kind": "poem",
            "title": " ",
            "description": "",
            "version": "v1",
            "body": "No disclaimer here.",
        }
    )
    errors = validate_template(template)["errors"]
    assert any(error.startswith("id:") for error in errors)
    assert any(error.startswith("kind:") for error in errors)
    assert "title: must be a non-empty string" in errors
    assert "description: must be a non-empty string" in errors
    assert "version: must be semver such as 1.0.0" in errors


def test_system_prompt_must_include_not_legal_advice():
    template = base_template()
    template["body"] = "You work for the {{team}} team."
    errors = validate_template(template)["errors"]
    assert "body: a system_prompt must include 'Not legal advice'" in errors


def test_variable_errors():
    template = base_template()
    template["variables"] = ["team", "team"]
    template["body"] = "Hello {{team}} and {{missing}}."
    errors = validate_template(template)["errors"]
    assert any("variables: duplicates: team" in error for error in errors)
    assert any("used in body but not declared: missing" in error for error in errors)
    template = base_template()
    template["variables"] = ["team", "unused"]
    errors = validate_template(template)["errors"]
    assert any("declared but not used in body: unused" in error for error in errors)


def test_variables_type_error():
    template = base_template()
    template["variables"] = "team"
    assert any(error.startswith("variables: must be a list") for error in validate_template(template)["errors"])


def test_safety_flags_are_required():
    for key in ("not_legal_advice", "human_review_required"):
        template = base_template()
        template["safety"] = {"not_legal_advice": True, "human_review_required": True}
        template["safety"][key] = False
        assert f"safety.{key}: must be true" in validate_template(template)["errors"]
    template = base_template()
    template["safety"] = None
    assert any(error.startswith("safety: object") for error in validate_template(template)["errors"])


def test_escalation_rule_must_mention_human():
    template = base_template()
    template["kind"] = "escalation_rule"
    template["body"] = "Escalate when needed. Not legal advice."
    assert "body: an escalation_rule must mention human escalation" in validate_template(template)["errors"]


def test_body_and_required_fields():
    template = base_template()
    template["body"] = "   "
    template.pop("title")
    template.pop("description")
    template.pop("version")
    errors = validate_template(template)["errors"]
    assert "body: must be a non-empty string" in errors
    assert "title: must be a non-empty string" in errors
    assert "description: must be a non-empty string" in errors
    assert any(error.startswith("version:") for error in errors)


def test_load_unknown_and_invalid_names():
    with pytest.raises(TemplateError) as excinfo:
        load_template("nope")
    assert excinfo.value.code == "unknown_template"
    assert "available:" in excinfo.value.details[0]
    for name in ("../x", "Bad", "a" * 65, ""):
        with pytest.raises(TemplateError) as excinfo:
            load_template(name)
        assert excinfo.value.code == "invalid_name"


def test_load_uses_directory_and_checks_declared_id(tmp_path, monkeypatch):
    monkeypatch.setattr(templates, "TEMPLATES_DIR", tmp_path)
    valid = base_template()
    (tmp_path / "example_prompt.json").write_text(json.dumps(valid), encoding="utf-8")
    assert load_template("example_prompt")["id"] == "example_prompt"

    mismatched = copy.deepcopy(valid)
    mismatched["id"] = "other_id"
    (tmp_path / "example_prompt.json").write_text(json.dumps(mismatched), encoding="utf-8")
    with pytest.raises(TemplateError) as excinfo:
        load_template("example_prompt")
    assert excinfo.value.code == "invalid_template"
    assert "expected 'example_prompt'" in excinfo.value.message


def test_list_templates_reports_invalid_files(tmp_path, monkeypatch):
    monkeypatch.setattr(templates, "TEMPLATES_DIR", tmp_path)
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "bad.json").write_text(json.dumps({"id": "bad"}), encoding="utf-8")
    (tmp_path / "example_prompt.json").write_text(json.dumps(base_template()), encoding="utf-8")
    listed = list_templates()
    by_id = {item["id"]: item for item in listed}
    assert by_id["broken"]["valid"] is False
    assert by_id["bad"]["valid"] is False and by_id["bad"]["error_count"] > 0
    assert by_id["example_prompt"]["valid"] is True
    summary = validate_all()
    assert summary["ok"] is False and summary["count"] == 3 and summary["valid"] == 1


def test_validate_file_helpers(tmp_path):
    valid_path = tmp_path / "valid.json"
    valid_path.write_text(json.dumps(base_template()), encoding="utf-8")
    assert validate_template_file(valid_path)["valid"] is True
    assert load_template_file(valid_path)["id"] == "example_prompt"

    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(json.dumps({"id": "x"}), encoding="utf-8")
    assert validate_template_file(invalid_path)["valid"] is False
    with pytest.raises(TemplateError) as excinfo:
        load_template_file(invalid_path)
    assert excinfo.value.code == "invalid_template"
    assert excinfo.value.details

    with pytest.raises(TemplateError) as excinfo:
        validate_template_file(tmp_path / "missing.json")
    assert excinfo.value.code == "read_error"

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{oops", encoding="utf-8")
    with pytest.raises(TemplateError) as excinfo:
        validate_template_file(bad_json)
    assert excinfo.value.code == "invalid_json"
