"""Tests for the CLI."""

from __future__ import annotations

import json

from legal_agent_toolkit.cli import main


def test_cli_list(capsys):
    assert main(["list"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["count"] == 5
    assert [item["id"] for item in payload["templates"]][0] == "contract_reviewer"


def test_cli_show(capsys):
    assert main(["show", "legal_ops_assistant"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["template"]["id"] == "legal_ops_assistant"

    assert main(["show", "missing"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unknown_template"


def test_cli_validate_all_and_one(capsys):
    assert main(["validate"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["count"] == 5 and payload["valid"] == 5

    assert main(["validate", "escalation_rules"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["result"]["id"] == "escalation_rules"

    assert main(["validate", "missing"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unknown_template"


def test_cli_validate_file(capsys, tmp_path):
    valid = tmp_path / "valid.json"
    valid.write_text(
        json.dumps(
            {
                "id": "custom_prompt",
                "kind": "tool_use_pattern",
                "title": "Custom",
                "description": "Custom pattern.",
                "version": "1.0.0",
                "variables": ["tool_name"],
                "body": "Use {{tool_name}} only. Not legal advice; human review required.",
                "safety": {"not_legal_advice": True, "human_review_required": True},
            }
        ),
        encoding="utf-8",
    )
    assert main(["validate", "--file", str(valid)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["result"]["valid"] is True

    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps({"id": "x"}), encoding="utf-8")
    assert main(["validate", "--file", str(invalid)]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["result"]["errors"]

    assert main(["validate", "--file", str(tmp_path / "missing.json")]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "read_error"


def test_cli_render_text(capsys):
    rc = main(
        [
            "render",
            "legal_ops_assistant",
            "--var",
            "firm_name=Example Law LLP",
            "--var",
            "practice_area=commercial",
            "--var",
            "escalation_contact=legal-ops lead",
        ]
    )
    assert rc == 0
    output = capsys.readouterr().out
    assert output.startswith("You are a legal-operations assistant for Example Law LLP")
    assert "Not legal advice; human review required." in output
    assert output.endswith("\n")


def test_cli_render_json_and_vars_file(capsys, tmp_path):
    vars_file = tmp_path / "vars.json"
    vars_file.write_text(
        json.dumps(
            {
                "playbook_name": "Sales playbook",
                "reviewer_role": "commercial lawyer",
            }
        ),
        encoding="utf-8",
    )
    rc = main(
        [
            "render",
            "contract_reviewer",
            "--vars-file",
            str(vars_file),
            "--var",
            "reviewer_role=senior reviewer",
            "--format",
            "json",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert "against Sales playbook for a senior reviewer" in payload["text"]
    assert payload["variables_used"] == ["playbook_name", "reviewer_role"]
    assert payload["disclaimer"]


def test_cli_render_custom_file(capsys, tmp_path):
    template = tmp_path / "template.json"
    template.write_text(
        json.dumps(
            {
                "id": "custom",
                "kind": "tool_use_pattern",
                "title": "Custom",
                "description": "Custom pattern.",
                "version": "1.0.0",
                "variables": ["tool"],
                "body": "Call {{tool}}. Not legal advice; human review required.",
                "safety": {"not_legal_advice": True, "human_review_required": True},
            }
        ),
        encoding="utf-8",
    )
    assert main(["render", "--template-file", str(template), "--var", "tool=documents.read"]) == 0
    assert "Call documents.read." in capsys.readouterr().out


def test_cli_render_errors(capsys, tmp_path):
    assert main(["render", "legal_ops_assistant"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["error"]["code"] == "variable_mismatch"
    assert any("missing:" in detail for detail in payload["error"]["details"])

    assert main(["render"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "template_required"

    template = tmp_path / "t.json"
    template.write_text("{}", encoding="utf-8")
    assert main(["render", "tool_use_read_only", "--template-file", str(template)]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "template_conflict"

    bad_vars = tmp_path / "vars.json"
    bad_vars.write_text("[1, 2]", encoding="utf-8")
    assert main(["render", "tool_use_read_only", "--vars-file", str(bad_vars)]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_values"


def test_cli_var_requires_equals():
    try:
        main(["render", "tool_use_read_only", "--var", "noequals"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("argparse should exit 2")


def test_cli_version(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("--version should exit")
    assert "legal-agent-toolkit 0.1.0" in capsys.readouterr().out
