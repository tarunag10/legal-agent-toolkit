# legal-agent-toolkit

[![CI](https://github.com/tarunag10/legal-agent-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/tarunag10/legal-agent-toolkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Reusable patterns, prompts, and examples for legal operations agents.

A small, dependency-free starter kit in Python 3.10+: five versioned prompt
templates (system prompts, a read-only tool-use pattern, escalation/refusal
rules), a validator that enforces declared variables and safety flags, and a
renderer CLI. Runs locally; no network, no LLM, no runtime dependencies.

## What this is

- **Template library** - JSON templates with `id`, `kind`, `version`,
  `variables`, `body`, `safety` flags and notes, bundled as package data.
- **Validator** - checks ids, kinds, semver, required fields, declared vs used
  `{{variables}}`, that `safety.not_legal_advice` and
  `safety.human_review_required` are true, that system prompts carry "Not legal
  advice", and that escalation rules mention human escalation.
- **Renderer CLI** - fills variables with exact-match checking (missing or
  unused variables are errors), outputs text or JSON with metadata.
- **Custom templates** - validate and render your own JSON template files.

## Bundled templates

| Id | Kind | Purpose |
| -- | ---- | ------- |
| `legal_ops_assistant` | system_prompt | General legal-ops assistant: sources, read-only defaults, escalation, disclaimer |
| `contract_reviewer` | system_prompt | Clause-by-clause review against a playbook with citations and reviewer questions |
| `tool_use_read_only` | tool_use_pattern | Call read-only tools, record hashes, cite outputs, wait for approval before writes |
| `escalation_rules` | escalation_rule | When to escalate to a human, message format and deadline note |
| `refusal_and_uncertainty` | escalation_rule | Say "I don't know", decline out-of-scope work, state assumptions |

## What this is not

- Not an agent runtime, framework, or SDK: it does not call an LLM or run tools.
- Not legal advice; templates are examples to adapt.
- Not a general templating engine: only `{{variable}}` substitution, no
  conditionals, loops, or filtering.
- No network, no database, no third-party runtime dependencies.

## Install

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Or with uv:

```bash
uv venv
uv pip install -e ".[dev]"
```

Without installing: `PYTHONPATH=src python3 -m legal_agent_toolkit --help`.

## Usage

### List templates

```bash
legal-agent-toolkit list
```

```json
{
  "ok": true,
  "count": 5,
  "templates": [
    {
      "id": "contract_reviewer",
      "kind": "system_prompt",
      "title": "Contract reviewer",
      "description": "System prompt for clause-by-clause contract review against a playbook, with citations and reviewer questions.",
      "version": "1.0.0",
      "valid": true,
      "error_count": 0
    }
  ]
}
```

### Validate

```bash
legal-agent-toolkit validate            # all bundled templates
legal-agent-toolkit validate --file my-template.json
```

```json
{
  "ok": true,
  "count": 5,
  "valid": 5,
  "results": [
    {
      "file": "contract_reviewer.json",
      "id": "contract_reviewer",
      "kind": "system_prompt",
      "version": "1.0.0",
      "valid": true,
      "errors": [],
      "variables": ["playbook_name", "reviewer_role"],
      "placeholders": ["playbook_name", "reviewer_role"]
    }
  ]
}
```

`validate --file` exits 1 with the error list when a custom template is
invalid; file/JSON problems exit 2 with `error.code` (`read_error`,
`invalid_encoding` for malformed UTF-8, or `invalid_json`).
Use either an id or `--file`, not both. `validate` without arguments checks
the bundled catalogue, including filename/id consistency; an empty catalogue
fails validation. `list` is an inventory, not an assertion that every template
is valid. Check each entry's `valid` field or run `validate`.

### Render

```bash
legal-agent-toolkit render legal_ops_assistant \
  --var firm_name="Example Law LLP" \
  --var practice_area=commercial \
  --var escalation_contact="legal-ops lead"
```

```text
You are a legal-operations assistant for Example Law LLP, supporting the commercial team.

Use only the documents and tool results provided in this session. If a fact is not supported, say so instead of filling the gap.
...
End every response with: "Not legal advice; human review required."
```

Text output preserves the rendered body and adds the full package disclaimer
when the authored template does not already contain the full disclaimer or the
complete standard notice ("Not legal advice; human review required.").
Matching is case-insensitive; a notice present only in substituted input does
not suppress the fallback. Existing notices are not removed.

JSON output keeps the rendered body in `text`, the full package disclaimer in
`disclaimer`, and the declared safety flags in `safety`. Consumers must retain
the envelope (or use text output for a human-facing prompt), not extract the
raw `text` field and discard its metadata:

```bash
legal-agent-toolkit render contract_reviewer \
  --var playbook_name="Sales playbook" --var reviewer_role="commercial lawyer" --format json
```

```json
{
  "ok": true,
  "id": "contract_reviewer",
  "kind": "system_prompt",
  "title": "Contract reviewer",
  "version": "1.0.0",
  "text": "You are reviewing a contract against Sales playbook for a commercial lawyer. …",
  "variables_used": ["playbook_name", "reviewer_role"],
  "safety": {"not_legal_advice": true, "human_review_required": true},
  "disclaimer": "Template output is a starting pattern for legal-ops agents, not legal advice. A qualified human reviewer must check every draft before it is relied on."
}
```

Many variables can come from a UTF-8 JSON object file; `--var` overrides it.
Both template and value files reject duplicate keys, non-finite numbers,
unpaired Unicode surrogates and inputs that cannot be decoded or parsed.
Files must be regular files. They are read into memory:

```bash
legal-agent-toolkit render legal_ops_assistant --vars-file vars.json
```

Custom templates:

```bash
legal-agent-toolkit validate --file my-template.json
legal-agent-toolkit render --template-file my-template.json --var team=commercial
```

### Template format

```json
{
  "id": "example_prompt",
  "kind": "system_prompt",
  "title": "Example prompt",
  "description": "What this template is for.",
  "version": "1.0.0",
  "variables": ["team"],
  "body": "You support the {{team}} team. Not legal advice; human review required.",
  "safety": {"not_legal_advice": true, "human_review_required": true},
  "notes": "Optional note for maintainers."
}
```

Validation rules:

- `id`: 1-64 chars, starting with a lowercase ASCII letter, then lowercase
  ASCII letters/digits/underscore. Bundled filenames must match the id;
  explicitly supplied custom filenames need not.
- `kind`: `system_prompt`, `tool_use_pattern` or `escalation_rule`.
- `title`, `description`, `body`: non-empty strings; `version`: semver.
- `variables`: identifier list with no duplicates; placeholders used in `body`
  and declared variables must match exactly (no undeclared, no unused).
  A malformed or leftover opening `{{` delimiter is rejected.
- `safety`: both `not_legal_advice` and `human_review_required` must be `true`.
- `system_prompt` bodies must include "Not legal advice"; `escalation_rule`
  bodies must mention human escalation.

### Library

```python
from legal_agent_toolkit.templates import (
    list_templates, load_template, validate_template, render_template,
)

print(list_templates())
template = load_template("legal_ops_assistant")
print(validate_template(template)["valid"])
rendered = render_template(
    "legal_ops_assistant",
    {"firm_name": "Example Law LLP", "practice_area": "commercial",
     "escalation_contact": "legal-ops lead"},
)
print(rendered["text"])
```

## Safety model

Bundled templates instruct read-only work, explicit human approval before
writes, a "not legal advice" disclaimer, and named human escalation.
Validation checks declared safety flags and required wording; rendering
preserves the disclaimer as described above. These are prompt instructions
and metadata, not runtime authorization or proof that a model will comply.
The calling agent must enforce tool allowlists, permissions, approval and
output review independently. Rendering is deterministic, local, and writes
only to stdout. See [SAFETY.md](SAFETY.md) and
[agent integration](docs/agent-integration.md).

### CLI exit codes

| Code | Meaning |
| -- | -- |
| 0 | Successful operation (including list inventory, help and version) |
| 1 | Validation report found invalid templates or an empty bundled catalogue |
| 2 | Input, rendering, file or argument error; JSON `ok: false` and `error.code` on stdout |

Even when text rendering is requested, input errors return JSON, with no
partial rendered prompt. CLI syntax/usage errors return `invalid_arguments`;
`--help` and `--version` remain plain text. The calling process should check
the exit code before consuming stdout.

## Scope and limitations

- Templates are patterns, not legal advice or complete policies; adapt wording
  to your firm and get it reviewed.
- Substitution is literal (`{{name}}` -> value), values are not escaped or
  interpreted. A value containing `{{` will leave an unresolved placeholder and
  the renderer raises `unresolved_variable`.
- No conditionals, loops, includes, or JSON schema validation of values.
- Validation is structural and wording-based; it cannot judge prompt quality.
- The CLI prints rendered prompts to stdout only; saving files is left to the
  caller (`> prompt.txt`).
- No LLM call is made; input size, token limits, externally enforced runtime
  permissions, output encoding (use UTF-8) and model behaviour are your concern.

## Not legal advice

Templates and rendered prompts are starting patterns, not legal advice. A
qualified human reviewer must check every draft and every agent output.

## Development

```bash
ruff check .
pytest
python evals/run_evals.py
```

CI runs the same on Python 3.10-3.13. See [CONTRIBUTING.md](CONTRIBUTING.md),
[ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), [AGENTS.md](AGENTS.md).

## License

MIT - see [LICENSE](LICENSE).
