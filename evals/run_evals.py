"""Deterministic evals for legal-agent-toolkit (no network, no LLM)."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from legal_agent_toolkit.cli import main  # noqa: E402
from legal_agent_toolkit.templates import (  # noqa: E402
    TEMPLATES_DIR,
    TemplateError,
    render_template,
    validate_all,
    validate_template,
    validate_template_file,
)

MISSING = object()


def matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        if set(expected) == {"$contains"}:
            needle = expected["$contains"]
            if isinstance(actual, str):
                return isinstance(needle, str) and needle in actual
            if isinstance(actual, list):
                if isinstance(needle, str):
                    return any(isinstance(item, str) and needle in item for item in actual)
                return any(matches(item, needle) for item in actual)
            return False
        if set(expected) == {"$len"}:
            try:
                return len(actual) == expected["$len"]
            except TypeError:
                return False
        if set(expected) == {"$gte"}:
            return isinstance(actual, (int, float)) and actual >= expected["$gte"]
        if not isinstance(actual, dict):
            return False
        return all(matches(actual.get(key, MISSING), value) for key, value in expected.items())
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(matches(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return actual == expected


def run_case(case: dict[str, Any], tmp: Path) -> tuple[bool, str]:
    kind = case["kind"]
    if kind == "render":
        try:
            result = {"ok": True, **render_template(case["template"], case.get("values", {}))}
            result["text_sha256"] = hashlib.sha256(result["text"].encode("utf-8")).hexdigest()
        except TemplateError as exc:
            result = {"ok": False, "error": exc.to_dict()}
        return matches(result, case["expect"]), json.dumps(result, ensure_ascii=False)[:600]

    if kind == "validate":
        if "template_id" in case:
            report = validate_template_file(TEMPLATES_DIR / f"{case['template_id']}.json")
        else:
            report = validate_template(case["template"])
        return matches(report, case["expect"]), json.dumps(report, sort_keys=True)[:500]

    if kind == "validate_all":
        report = validate_all()
        return matches(report, case["expect"]), json.dumps(report, sort_keys=True)[:400]

    if kind == "cli":
        for name, fixture in case.get("files", {}).items():
            if Path(name).name != name or name in ("", ".", ".."):
                raise ValueError("eval fixture must be a local filename")
            path = tmp / name
            if "hex" in fixture:
                path.write_bytes(bytes.fromhex(fixture["hex"]))
            else:
                path.write_text(json.dumps(fixture["json"]), encoding="utf-8")
        args = [arg.replace("{tmp}", str(tmp)) for arg in case["args"]]
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            try:
                exit_code = main(args)
            except SystemExit as exc:
                exit_code = exc.code
        output = buffer.getvalue()
        ok = exit_code == case["expect_exit"]
        if ok and case.get("expect_json") is not None:
            ok = matches(json.loads(output), case["expect_json"])
        if ok and case.get("expect_text_contains") is not None:
            ok = all(needle in output for needle in case["expect_text_contains"])
        if ok and case.get("expect_text") is not None:
            ok = output == case["expect_text"]
        return ok, output.strip()[:400]

    raise ValueError(f"unknown eval kind {kind!r}")


def main_evals() -> int:
    cases = sorted((ROOT / "evals" / "cases").glob("*.json"))
    failures = 0
    for case_file in cases:
        case = json.loads(case_file.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp_name:
            try:
                ok, detail = run_case(case, Path(tmp_name))
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, f"{type(exc).__name__}: {exc}"
        print(f"{'PASS' if ok else 'FAIL'} {case['name']}" + ("" if ok else f" :: {detail}"))
        if not ok:
            failures += 1
    print(f"\n{len(cases) - failures}/{len(cases)} eval cases passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main_evals())
