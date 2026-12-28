"""Command-line interface: ``python -m legal_agent_toolkit``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from . import __version__
from .templates import (
    TemplateError,
    list_templates,
    load_template,
    load_template_file,
    read_json_file,
    render_template_data,
    validate_all,
    validate_template_file,
)


def _emit_json(payload: Any) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def _failure(code: str, message: str, details: list[str] | None = None) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message, "details": details or []}}


def _parse_var(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise argparse.ArgumentTypeError("--var must be KEY=VALUE")
    key, value = raw.split("=", 1)
    if not key:
        raise argparse.ArgumentTypeError("--var must have a non-empty KEY")
    return key, value


class _JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        _emit_json(_failure("invalid_arguments", message))
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = _JsonArgumentParser(
        prog="legal-agent-toolkit",
        description="Validate and render reusable legal-operations prompt templates.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list bundled templates")

    show = sub.add_parser("show", help="print one bundled template as JSON")
    show.add_argument("template_id")

    validate = sub.add_parser("validate", help="validate bundled templates or a custom file")
    validate.add_argument("template_id", nargs="?", help="bundled template id (omit to validate all)")
    validate.add_argument("--file", help="validate a custom template JSON file")

    render = sub.add_parser("render", help="render a template with values")
    render.add_argument("template_id", nargs="?", help="bundled template id")
    render.add_argument("--template-file", help="render a custom template JSON file")
    render.add_argument("--var", action="append", type=_parse_var, default=[], metavar="KEY=VALUE")
    render.add_argument("--vars-file", help="JSON object of variable values")
    render.add_argument("--format", choices=["text", "json"], default="text")
    return parser


def _collect_values(args: argparse.Namespace) -> dict[str, Any]:
    values: dict[str, Any] = {}
    if args.vars_file is not None:
        loaded = read_json_file(args.vars_file)
        if not isinstance(loaded, dict):
            raise TemplateError("invalid_values", f"{args.vars_file} must contain a JSON object")
        values.update(loaded)
    values.update(dict(args.var))
    return values


def _run_validate(args: argparse.Namespace) -> int:
    if args.template_id is not None and args.file is not None:
        _emit_json(_failure("template_conflict", "use either a template id or --file"))
        return 2
    try:
        if args.file is not None:
            report = validate_template_file(args.file)
            _emit_json({"ok": report["valid"], "result": report})
            return 0 if report["valid"] else 1
        if args.template_id is not None:
            template = load_template(args.template_id)
            report = {
                "id": template["id"],
                "kind": template["kind"],
                "title": template["title"],
                "version": template["version"],
                "valid": True,
                "errors": [],
                "variables": sorted(template["variables"]),
            }
            _emit_json({"ok": True, "result": report})
            return 0
        summary = validate_all()
        _emit_json(summary)
        return 0 if summary["ok"] else 1
    except TemplateError as exc:
        _emit_json({"ok": False, "error": exc.to_dict()})
        return 2


def _run_render(args: argparse.Namespace) -> int:
    if args.template_id is None and args.template_file is None:
        _emit_json(_failure("template_required", "provide a template id or --template-file"))
        return 2
    if args.template_id is not None and args.template_file is not None:
        _emit_json(_failure("template_conflict", "use either a template id or --template-file"))
        return 2
    try:
        values = _collect_values(args)
        template = (
            load_template_file(args.template_file)
            if args.template_file is not None
            else load_template(args.template_id)
        )
        result = render_template_data(template, values)
    except TemplateError as exc:
        _emit_json({"ok": False, "error": exc.to_dict()})
        return 2
    if args.format == "json":
        _emit_json({"ok": True, **result})
    else:
        text = result["text"]
        # Only an authored, complete notice counts; a substituted value cannot
        # suppress the fallback. Preserve the bundled and custom body verbatim.
        body = template["body"].casefold()
        disclaimer = result["disclaimer"]
        if (
            "not legal advice; human review required." not in body
            and disclaimer.casefold() not in body
        ):
            text += ("\n" if text.endswith("\n") else "\n\n") + disclaimer
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "list":
        try:
            templates = list_templates()
        except TemplateError as exc:
            _emit_json({"ok": False, "error": exc.to_dict()})
            return 2
        _emit_json({"ok": True, "count": len(templates), "templates": templates})
        return 0

    if args.command == "show":
        try:
            _emit_json({"ok": True, "template": load_template(args.template_id)})
        except TemplateError as exc:
            _emit_json({"ok": False, "error": exc.to_dict()})
            return 2
        return 0

    if args.command == "validate":
        return _run_validate(args)

    if args.command == "render":
        return _run_render(args)

    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
