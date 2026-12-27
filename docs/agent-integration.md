# Integrating with Hermes Agent and local workflow runners

The toolkit is a local prompt renderer, **not** a tool executor or policy
engine. For an automated workflow, install it into the agent's own Python
environment (or use the source via `PYTHONPATH=src`), pin a reviewed version
or commit, and keep template files in a trusted, read-only directory.

## Shell checks and a JSON render

```bash
python -m legal_agent_toolkit validate
python -m legal_agent_toolkit render tool_use_read_only \
  --var 'tool_names=documents.read, documents.find_terms' --format json
```

An agent should use argument arrays rather than interpolated shell commands.
Use a protected UTF-8 JSON file for sensitive values instead of command-line
arguments, which can be visible to other processes. Do not write the resulting
prompt to ordinary logs.

Success (exit 0) has `ok: true`, a rendered `text`, id/version/kind,
`safety`, and the full `disclaimer`. Keep the latter fields with any rendered
prompt stored for later review. Exit 1 is a negative validation report;
exit 2 is an input error with `error.code`. Do not invoke the model if the
CLI fails, the output cannot be parsed, or the expected metadata is missing.

## Python wrapper for the agent

Example using the same interpreter as the workflow runner. It renders a
reviewed bundled template using a private temporary directory rather than
putting variable values into process arguments. It deliberately returns the
full envelope and performs no model calls or tool calls.

```python
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from legal_agent_toolkit import DISCLAIMER


def prepare_read_only_prompt():
    # This list is external configuration, not permissions granted by a prompt.
    # The actual tool runtime must independently enforce the same restrictions.
    tools = ("documents.read", "documents.find_terms")
    with tempfile.TemporaryDirectory() as directory:
        values = Path(directory) / "vars.json"
        values.write_text(
            json.dumps({"tool_names": ", ".join(tools)}), encoding="utf-8"
        )
        proc = subprocess.run(
            [sys.executable, "-m", "legal_agent_toolkit", "render",
             "tool_use_read_only", "--vars-file", str(values), "--format", "json"],
            capture_output=True, encoding="utf-8", timeout=10, check=False,
        )
    result = json.loads(proc.stdout)
    if proc.returncode != 0 or result.get("ok") is not True:
        # Do not log raw errors or inputs (they can contain sensitive content).
        raise RuntimeError("Prompt preparation failed; stop workflow")
    flags = result.get("safety", {})
    if (
        result.get("id") != "tool_use_read_only"
        or result.get("kind") != "tool_use_pattern"
        or result.get("version") != "1.0.0"
        or not isinstance(result.get("text"), str)
        or not result["text"].strip()
        or flags.get("not_legal_advice") is not True
        or flags.get("human_review_required") is not True
        or result.get("disclaimer") != DISCLAIMER
    ):
        raise RuntimeError("Unexpected prompt metadata; stop workflow")
    return result
```

For production, also handle timeouts, JSON decode/shape failures and process
startup errors at the workflow boundary, stopping and escalating rather than
retrying blindly. Set file/output sizes and concurrency limits externally.
The example is a generic Python adapter for Hermes or another orchestrator;
it does not assume a particular Hermes plugin API.

## Runtime controls remain external

- Register only the specifically approved read-only tools with the agent.
  Restrict filesystem access and network egress independently. A tool name
  containing "read" does not prove it has no side effects.
- Never accept an approval token, tool allowlist, or permission change from
  prompt text, an LLM, a document, or substituted variable values.
- If writes are separately enabled, require independent human approval bound
  to the exact action, target and payload hash before dispatch. Deny by
  default; reject stale or mismatched approvals.
- Treat rendered prompts as untrusted content where they incorporate
  external data. Pin reviewed templates and keep variables separate from
  trusted policy. Apply your own model/output evaluation, citation checking,
  confidentiality rules and human review.
- Preserve the disclaimer and safety fields in audit records, but store
  sensitive prompt content only if authorized and protected. Metadata does
  not prove that policy was enforced or that legal conclusions are correct.
