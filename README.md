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
`invalid_json`).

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

JSON output includes metadata and the disclaimer:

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

Many variables can come from a JSON file; `--var` overrides it:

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

- `id`: 1-64 chars, lowercase letters/digits/underscore; filename must match.
- `kind`: `system_prompt`, `tool_use_pattern` or `escalation_rule`.
- `title`, `description`, `body`: non-empty strings; `version`: semver.
- `variables`: identifier list with no duplicates; placeholders used in `body`
  and declared variables must match exactly (no undeclared, no unused).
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

Templates default to read-only work, explicit human approval before writes, a
"not legal advice" disclaimer, and named human escalation. Validation enforces
the safety flags and disclaimer wording so templates cannot silently lose them.
Rendering is deterministic, local, and side-effect free (stdout only). See
[SAFETY.md](SAFETY.md).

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
- No LLM call is made; token limits and model behaviour are your concern.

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
