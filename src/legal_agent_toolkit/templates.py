"""Validation and rendering for prompt/pattern templates."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from . import DISCLAIMER

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
KINDS = ("system_prompt", "tool_use_pattern", "escalation_rule")
_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")
_SEMVER_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
_VARIABLE_NAME_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")
_SAFETY_KEYS = ("not_legal_advice", "human_review_required")


class TemplateError(ValueError):
    """Validation or rendering error with a stable code."""

    def __init__(self, code: str, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


def extract_variables(text: str) -> list[str]:
    """Return variables referenced as ``{{name}}`` in order of first use."""
    return list(dict.fromkeys(_VAR_RE.findall(text)))


def validate_template(template: Any) -> dict[str, Any]:
    """Validate a template dict. Never raises; returns ``{valid, errors, ...}``."""
    errors: list[str] = []
    if not isinstance(template, dict):
        return {
            "id": None,
            "kind": None,
            "valid": False,
            "errors": ["template: must be a JSON object"],
            "variables": [],
            "placeholders": [],
        }
    template_id = template.get("id")
    kind = template.get("kind")
    if not isinstance(template_id, str) or not _ID_RE.fullmatch(template_id):
        errors.append("id: use 1-64 chars of lowercase letters, digits or '_'")
    if kind not in KINDS:
        errors.append(f"kind: must be one of {', '.join(KINDS)}")
    if not isinstance(template.get("title"), str) or not template["title"].strip():
        errors.append("title: must be a non-empty string")
    if not isinstance(template.get("description"), str) or not template["description"].strip():
        errors.append("description: must be a non-empty string")
    if not isinstance(template.get("version"), str) or not _SEMVER_RE.fullmatch(template["version"]):
        errors.append("version: must be semver such as 1.0.0")

    body = template.get("body")
    if not isinstance(body, str) or not body.strip():
        errors.append("body: must be a non-empty string")
        body = ""
    variables = template.get("variables")
    declared: list[str] = []
    if not isinstance(variables, list) or not all(
        isinstance(item, str) and _VARIABLE_NAME_RE.fullmatch(item) for item in variables
    ):
        errors.append("variables: must be a list of identifier strings")
    else:
        declared = list(variables)
        duplicates = sorted({name for name in declared if declared.count(name) > 1})
        if duplicates:
            errors.append("variables: duplicates: " + ", ".join(duplicates))
    if "{{" in _VAR_RE.sub("", body):
        errors.append("body: malformed {{placeholder}}")
    used = extract_variables(body)
    undeclared = sorted(set(used) - set(declared))
    unused = sorted(set(declared) - set(used))
    if undeclared:
        errors.append("variables: used in body but not declared: " + ", ".join(undeclared))
    if unused:
        errors.append("variables: declared but not used in body: " + ", ".join(unused))

    safety = template.get("safety")
    if not isinstance(safety, dict):
        errors.append("safety: object with not_legal_advice and human_review_required is required")
    else:
        for key in _SAFETY_KEYS:
            if safety.get(key) is not True:
                errors.append(f"safety.{key}: must be true")
    if kind == "system_prompt" and "not legal advice" not in body.lower():
        errors.append("body: a system_prompt must include 'Not legal advice'")
    if kind == "escalation_rule" and "human" not in body.lower():
        errors.append("body: an escalation_rule must mention human escalation")

    return {
        "id": template_id,
        "kind": kind,
        "title": template.get("title"),
        "version": template.get("version"),
        "valid": not errors,
        "errors": errors,
        "variables": sorted(declared),
        "placeholders": used,
    }


def _template_files() -> list[Path]:
    try:
        return sorted(path for path in TEMPLATES_DIR.iterdir() if path.suffix == ".json")
    except OSError as exc:
        raise TemplateError("read_error", f"could not list {TEMPLATES_DIR}: {exc}") from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_json_file(path: str | Path) -> Any:
    """Read a local UTF-8 JSON file with consistent, structured input errors."""
    source = Path(path)
    try:
        if not source.is_file():
            raise TemplateError("read_error", f"not a regular file: {source}")
        raw = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise TemplateError("read_error", f"could not read {source}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise TemplateError("invalid_encoding", f"{source} is not valid UTF-8: {exc}") from exc
    try:
        data = json.loads(raw, object_pairs_hook=_unique_object)
        # Python accepts non-finite numbers and escaped lone surrogates by default.
        # Reject them before they can cause invalid JSON or a text encoding failure.
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return data
    except (ValueError, RecursionError) as exc:
        raise TemplateError("invalid_json", f"{source} is not valid supported JSON: {exc}") from exc


def _validate_bundled(template: Any, path: Path) -> dict[str, Any]:
    report = validate_template(template)
    if report["id"] != path.stem:
        report["errors"].append(
            f"id: template file {path.name} declares id {report['id']!r}, expected {path.stem!r}"
        )
        report["valid"] = False
    return report


def list_templates() -> list[dict[str, Any]]:
    """Summaries of bundled templates; invalid templates are still listed."""
    result: list[dict[str, Any]] = []
    for path in _template_files():
        try:
            template = read_json_file(path)
        except TemplateError as exc:
            result.append(
                {
                    "id": path.stem,
                    "kind": None,
                    "title": None,
                    "description": None,
                    "version": None,
                    "valid": False,
                    "error_count": len(exc.details) or 1,
                    "error": exc.to_dict(),
                }
            )
            continue
        report = _validate_bundled(template, path)
        result.append(
            {
                "id": template.get("id") if isinstance(template, dict) else path.stem,
                "kind": template.get("kind") if isinstance(template, dict) else None,
                "title": template.get("title") if isinstance(template, dict) else None,
                "description": template.get("description") if isinstance(template, dict) else None,
                "version": template.get("version") if isinstance(template, dict) else None,
                "valid": report["valid"],
                "error_count": len(report["errors"]),
            }
        )
    return result


def validate_all() -> dict[str, Any]:
    """Validate every bundled template file; returns a summary and per-file results."""
    results: list[dict[str, Any]] = []
    for path in _template_files():
        try:
            template = read_json_file(path)
        except TemplateError as exc:
            results.append({
                "file": path.name, "id": path.stem, "valid": False,
                "errors": [exc.message], "error": exc.to_dict(),
            })
            continue
        report = _validate_bundled(template, path)
        results.append({"file": path.name, **report})
    valid_count = sum(1 for result in results if result["valid"])
    return {
        "ok": bool(results) and valid_count == len(results),
        "count": len(results),
        "valid": valid_count,
        "results": results,
    }


def template_path(template_id: str) -> Path:
    if not isinstance(template_id, str) or not _ID_RE.fullmatch(template_id):
        raise TemplateError(
            "invalid_name", f"invalid template id {template_id!r}: use lowercase letters, digits or '_'"
        )
    return TEMPLATES_DIR / f"{template_id}.json"


def load_template(template_id: str) -> dict[str, Any]:
    """Load and validate a bundled template; raises TemplateError on problems."""
    path = template_path(template_id)
    try:
        exists = path.is_file()
    except OSError as exc:
        raise TemplateError("read_error", f"could not access {path}: {exc}") from exc
    if not exists:
        raise TemplateError(
            "unknown_template",
            f"no template with id {template_id!r}",
            [f"available: {', '.join(sorted(p.stem for p in _template_files()))}"],
        )
    template = read_json_file(path)
    if not isinstance(template, dict):
        raise TemplateError("invalid_template", f"template {template_id!r} must be a JSON object")
    if template.get("id") != template_id:
        raise TemplateError(
            "invalid_template",
            f"template file {path.name} declares id {template.get('id')!r}, expected {template_id!r}",
        )
    report = validate_template(template)
    if not report["valid"]:
        raise TemplateError(
            "invalid_template", f"template {template_id!r} failed validation", report["errors"]
        )
    return template


def validate_template_file(path: str | Path) -> dict[str, Any]:
    """Read and validate a custom template file; returns the validation report."""
    source = Path(path)
    return validate_template(read_json_file(source))


def load_template_file(path: str | Path) -> dict[str, Any]:
    """Read and validate a custom template file; raises on invalid templates."""
    source = Path(path)
    template = read_json_file(source)
    report = validate_template(template)
    if not report["valid"]:
        raise TemplateError(
            "invalid_template", f"template file {source.name} failed validation", report["errors"]
        )
    return template


def render_template_data(template: dict[str, Any], values: dict[str, Any] | None = None) -> dict[str, Any]:
    """Render an in-memory template dict with ``values``; validates both."""
    report = validate_template(template)
    if not report["valid"]:
        raise TemplateError(
            "invalid_template", f"template {report['id']!r} failed validation", report["errors"]
        )
    if values is None:
        values = {}
    if not isinstance(values, dict):
        raise TemplateError("invalid_values", "values must be a JSON object")
    if not all(isinstance(key, str) for key in values):
        raise TemplateError("invalid_values", "values must have string keys")
    declared = set(report["variables"])
    provided = set(values)
    missing = sorted(declared - provided)
    unknown = sorted(provided - declared)
    if missing or unknown:
        details = []
        if missing:
            details.append("missing: " + ", ".join(missing))
        if unknown:
            details.append("unused: " + ", ".join(unknown))
        raise TemplateError(
            "variable_mismatch",
            f"variables do not match template {template['id']!r}",
            details,
        )

    def replace(match: re.Match[str]) -> str:
        value = values[match.group(1)]
        return "" if value is None else str(value)

    text = _VAR_RE.sub(replace, template["body"])
    if "{{" in text:
        raise TemplateError("unresolved_variable", "rendered text still contains {{placeholders}}")
    return {
        "id": template["id"],
        "kind": template["kind"],
        "title": template["title"],
        "version": template["version"],
        "text": text,
        "variables_used": sorted(declared),
        "safety": dict(template["safety"]),
        "notes": template.get("notes", ""),
        "disclaimer": DISCLAIMER,
    }


def render_template(template_id: str, values: dict[str, Any] | None = None) -> dict[str, Any]:
    """Load a bundled template and render it with ``values``."""
    return render_template_data(load_template(template_id), values)


def template_variables(template_id: str) -> Iterable[str]:
    """Declared variables for a bundled template."""
    return validate_template(load_template(template_id))["variables"]
