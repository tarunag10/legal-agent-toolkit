"""Regression coverage for safe rendering and machine-readable input failures."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from legal_agent_toolkit import DISCLAIMER, templates
from legal_agent_toolkit.cli import main
from legal_agent_toolkit.templates import TemplateError, render_template, render_template_data

NOTICE = "Not legal advice; human review required."


def custom(kind="tool_use_pattern", body="Read only.", variables=None):
    return {
        "id": "custom",
        "kind": kind,
        "title": "Custom",
        "description": "A local prompt pattern.",
        "version": "1.0.0",
        "variables": variables if variables is not None else [],
        "body": body,
        "safety": {"not_legal_advice": True, "human_review_required": True},
    }


def write_template(tmp_path, template):
    path = tmp_path / "template.json"
    path.write_text(json.dumps(template), encoding="utf-8")
    return str(path)


def assert_cli_error(capsys, args, code):
    assert main(args) == 2
    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == code
    assert isinstance(payload["error"]["message"], str)
    assert isinstance(payload["error"]["details"], list)
    assert "text" not in payload


@pytest.mark.parametrize(
    "kind,body",
    [
        ("tool_use_pattern", "Read documents only."),
        ("escalation_rule", "Ask a human for a decision."),
        ("system_prompt", "Not legal advice. Review the document."),
        ("tool_use_pattern", "Read documents only.\n"),
    ],
)
def test_text_fallback_and_json_metadata(capsys, tmp_path, kind, body):
    path = write_template(tmp_path, custom(kind, body))
    args = ["render", "--template-file", path]
    assert main(args) == 0
    out = capsys.readouterr()
    assert out.err == ""
    assert out.out == body + ("\n" if body.endswith("\n") else "\n\n") + DISCLAIMER + "\n"
    assert out.out.count(DISCLAIMER) == 1

    assert main(args + ["--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["text"] == body
    assert payload["disclaimer"] == DISCLAIMER
    assert payload["safety"] == {"not_legal_advice": True, "human_review_required": True}


@pytest.mark.parametrize("notice", [NOTICE, NOTICE.lower(), DISCLAIMER])
def test_complete_authored_notice_is_not_duplicated(capsys, tmp_path, notice):
    body = f"Read documents only. {notice}"
    path = write_template(tmp_path, custom(body=body))
    assert main(["render", "--template-file", path]) == 0
    assert capsys.readouterr().out == body + "\n"


def test_substituted_notice_does_not_suppress_fallback(capsys, tmp_path):
    path = write_template(tmp_path, custom(body="Data: {{note}}", variables=["note"]))
    assert main(["render", "--template-file", path, "--var", f"note={NOTICE}"]) == 0
    assert capsys.readouterr().out == f"Data: {NOTICE}\n\n{DISCLAIMER}\n"


@pytest.mark.parametrize(
    "template_id,values",
    [
        ("legal_ops_assistant", {"firm_name": "Example", "practice_area": "commercial", "escalation_contact": "reviewer"}),
        ("contract_reviewer", {"playbook_name": "Sales", "reviewer_role": "lawyer"}),
        ("tool_use_read_only", {"tool_names": "documents.read"}),
        ("escalation_rules", {"escalation_contact": "reviewer", "sla_note": "4h"}),
        ("refusal_and_uncertainty", {"scope_note": "contracts"}),
    ],
)
def test_bundled_text_unchanged(capsys, template_id, values):
    args = ["render", template_id]
    for key, value in values.items():
        args += ["--var", f"{key}={value}"]
    assert main(args) == 0
    assert capsys.readouterr().out == render_template(template_id, values)["text"] + "\n"


@pytest.mark.parametrize(
    "data,code",
    [
        (b'{"body":"\xff"}', "invalid_encoding"),
        (b'{"body":', "invalid_json"),
        (b'{"a":1,"a":2}', "invalid_json"),
        (b'{"a":NaN}', "invalid_json"),
        (b'{"a":1e999}', "invalid_json"),
        (br'{"a":"\ud800"}', "invalid_json"),
    ],
)
@pytest.mark.parametrize("command", ["validate", "render", "vars"])
def test_malformed_file_errors(capsys, tmp_path, data, code, command):
    path = tmp_path / "bad.json"
    path.write_bytes(data)
    args = {
        "validate": ["validate", "--file", str(path)],
        "render": ["render", "--template-file", str(path)],
        "vars": ["render", "tool_use_read_only", "--vars-file", str(path)],
    }[command]
    assert_cli_error(capsys, args, code)


@pytest.mark.parametrize("command", ["validate", "render", "vars"])
def test_non_regular_file_error(capsys, tmp_path, command):
    args = {
        "validate": ["validate", "--file", str(tmp_path)],
        "render": ["render", "--template-file", str(tmp_path)],
        "vars": ["render", "tool_use_read_only", "--vars-file", str(tmp_path)],
    }[command]
    assert_cli_error(capsys, args, "read_error")


@pytest.mark.parametrize("kind", ["unsupported", None, ["system_prompt"], {}])
def test_unsupported_kind(capsys, tmp_path, kind):
    path = write_template(tmp_path, custom(kind=kind))
    assert main(["validate", "--file", path]) == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["ok"] and any(e.startswith("kind:") for e in report["result"]["errors"])
    assert_cli_error(capsys, ["render", "--template-file", path], "invalid_template")


def test_custom_missing_variables_and_invalid_safety(capsys, tmp_path):
    template = custom(body="Read {{document}}.", variables=["document"])
    path = write_template(tmp_path, template)
    assert_cli_error(capsys, ["render", "--template-file", path], "variable_mismatch")
    template["safety"]["human_review_required"] = False
    path = write_template(tmp_path, template)
    assert_cli_error(capsys, ["render", "--template-file", path], "invalid_template")


def test_bundled_corruption_and_mismatched_id(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(templates, "TEMPLATES_DIR", tmp_path)
    (tmp_path / "broken.json").write_bytes(b"\xff")
    (tmp_path / "mismatch.json").write_text(json.dumps(custom()), encoding="utf-8")
    (tmp_path / "custom.json").write_text(json.dumps(custom()), encoding="utf-8")
    assert main(["list"]) == 0
    inventory = json.loads(capsys.readouterr().out)
    assert [t["valid"] for t in inventory["templates"]] == [False, True, False]
    assert inventory["templates"][0]["error"]["code"] == "invalid_encoding"
    assert main(["validate"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["valid"] == 1 and report["count"] == 3
    assert report["results"][0]["error"]["code"] == "invalid_encoding"
    assert_cli_error(capsys, ["show", "broken"], "invalid_encoding")
    assert_cli_error(capsys, ["render", "broken"], "invalid_encoding")
    assert_cli_error(capsys, ["validate", "mismatch"], "invalid_template")


def test_empty_or_missing_catalogue(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(templates, "TEMPLATES_DIR", tmp_path)
    assert main(["validate"]) == 1
    assert json.loads(capsys.readouterr().out)["count"] == 0
    monkeypatch.setattr(templates, "TEMPLATES_DIR", tmp_path / "missing")
    assert_cli_error(capsys, ["validate"], "read_error")
    assert_cli_error(capsys, ["list"], "read_error")


@pytest.mark.parametrize("field,value", [("id", "custom\n"), ("version", "1.0.0\n"), ("variables", ["note\n"])])
def test_invalid_identifiers(field, value):
    template = custom()
    template[field] = value
    assert not templates.validate_template(template)["valid"]


@pytest.mark.parametrize("value", [None, [], "bad", 5])
def test_non_object_library_render(value):
    with pytest.raises(TemplateError) as exc:
        render_template_data(value)
    assert exc.value.code == "invalid_template"


def test_non_string_keys_rejected():
    with pytest.raises(TemplateError) as exc:
        render_template_data(custom(), {1: "a", "extra": 2})
    assert exc.value.code == "invalid_values"


@pytest.mark.parametrize("placeholder", ["{{missing", "{{bad-name}}", "{{", "{{{{note}}}}"])
def test_malformed_placeholder_rejected(placeholder):
    template = custom(body=f"Read {placeholder}.")
    assert not templates.validate_template(template)["valid"]
    with pytest.raises(TemplateError) as exc:
        render_template_data(custom(body="Data: {{note}}", variables=["note"]), {"note": placeholder})
    assert exc.value.code == "unresolved_variable"


def test_validate_conflicting_selectors(capsys, tmp_path):
    assert_cli_error(capsys, ["validate", "legal_ops_assistant", "--file", write_template(tmp_path, custom())], "template_conflict")


@pytest.mark.parametrize("args", [["render", "--var", "noequals"], ["render", "--format", "xml"], ["not-a-command"], []])
def test_argument_errors_are_json(capsys, args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["error"]["code"] == "invalid_arguments"


def test_process_exit_codes(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_bytes(b"\xff")
    invalid = write_template(tmp_path, custom(kind="unsupported"))
    for args, expected in [
        (["validate", "--file", str(bad)], 2),
        (["validate", "--file", invalid], 1),
        (["validate"], 0),
        (["render", "--var", "bad"], 2),
    ]:
        proc = subprocess.run([sys.executable, "-m", "legal_agent_toolkit", *args], capture_output=True, text=True, check=False)
        assert proc.returncode == expected
        assert proc.stderr == ""
        assert json.loads(proc.stdout)["ok"] is (expected == 0)



def test_decoder_recursion_error_is_structured(tmp_path, monkeypatch):
    path = tmp_path / "nested.json"
    path.write_text("[]", encoding="utf-8")

    def too_deep(*args, **kwargs):
        raise RecursionError("decoder depth exceeded")

    monkeypatch.setattr(templates.json, "loads", too_deep)
    with pytest.raises(TemplateError) as exc:
        templates.read_json_file(path)
    assert exc.value.code == "invalid_json"
