# Safety Model

`legal-agent-toolkit` holds prompt templates and rules for legal-operations
agents. Prompts are part of the control surface: they tell an agent what to
cite, when to ask for approval, and when to escalate. The bundled prompts describe
read-only work, explicit human approval before writes, a "not legal advice"
notice, and named human escalation. They do not enforce those operations or
permissions at runtime.

This file is written for both users and maintainers. It resolves the project's
safety documentation issue (#3).

## Read-only defaults

- Templates instruct the agent to use only supplied documents/tool results,
  cite sources, and draft work product for a human.
- The bundled `tool_use_read_only` pattern limits calls to named read-only tools
  and requires approval before any write (edit, upload, comment, PR).
- The toolkit itself does not call tools or an LLM; rendering and validation
  are pure functions, and the CLI writes only to stdout.
- No hidden outbound network calls, no telemetry. Standard library only.

## Human review requirements

- `safety.human_review_required` must be `true` on every template; validation
  fails otherwise.
- `safety.not_legal_advice` must be `true`; system prompts must contain "Not
  legal advice" in the body; escalation rules must mention human escalation.
- `escalation_rules` lists when a human decides: urgency/deadlines, ambiguity,
  scope, legal conclusions, sensitive data, writes, conflicting sources, low
  confidence. It requires a matter reference, reason, decision needed and
  deadline, and forbids self-approval.
- `refusal_and_uncertainty` tells the agent to say "I don't know", never invent
  citations/dates/clause names, state assumptions, and ask a human for legal
  conclusions.
- `legal_ops_assistant` and `contract_reviewer` instruct an agent to end its
  responses with "Not legal advice; human review required."
- Successful CLI text rendering adds the package disclaimer when the authored
  body lacks an exact complete standard notice. JSON retains the raw
  rendered `text`, `safety` flags and separate `disclaimer`.
  A caller must preserve that metadata; neither the flags nor wording
  establish that a later response is safe.

Approval should be specific to an action, target and output; the prompts ask
for the exact action, target and payload hash before a write.

## Explainability and auditability

- Every template is JSON with `id`, `kind`, `version`, `description`,
  `variables`, `body`, `safety` and optional `notes`; changes are reviewable in
  git and versioned.
- Validation reports errors per field (id, kind, body, variables, safety),
  including undeclared and unused placeholders and the exact safety flag that
  failed.
- Rendering is deterministic: same template + values -> same text. The JSON
  output includes `id`, `kind`, `version`, `title`, `variables_used`, `safety`,
  `notes` and the package disclaimer, so an output can be tied to the template
  version used.
- There is no built-in audit log: save the JSON render output or record the
  template `id` + `version` + values alongside the agent run. Do not store
  sensitive variable values unless needed.

## Sensitive data boundaries

Treat as sensitive unless a local policy says otherwise: privileged or
confidential legal material; personal, health, financial, employment, and
government-identifier data; credentials; investigations and audit evidence.

The toolkit minimises exposure:

- local, in-memory processing; values are used only for the render;
- no redaction is applied: do not put more personal data into variables than
  the prompt needs;
- `escalation_contact` should be a role or team, not a personal phone number;
- templates tell the agent to quote only what the task needs and to keep
  privileged/personal data confidential.

## Failure behaviour

- Unknown template: `unknown_template` (lists available ids); invalid id:
  `invalid_name`; missing/unreadable/non-regular file: `read_error`;
  malformed UTF-8: `invalid_encoding`; bad or unsupported JSON (including
  duplicate object keys, non-finite numbers or lone surrogates): `invalid_json`.
- CLI argument errors return `invalid_arguments`; conflicting bundled and
  custom selectors return `template_conflict`. Both exit 2.
- Invalid template: `invalid_template` with field errors; CLI `validate --file`
  exits 1 with the report for structurally invalid templates; the aggregate
  `validate` also exits 1 for invalid members or an empty catalogue. File,
  render and argument errors exit 2 with `error.code`. Aggregate inventory
  and validation results include per-file error metadata for unreadable files.
- Rendering with missing or unused variables: `variable_mismatch` with
  `missing:` / `unused:` details; value containing `{{` leaves an unresolved
  placeholder and raises `unresolved_variable`.
- Non-object values or template files: `invalid_values` / `invalid_template`.
- No partial prompt on input errors: the CLI prints text only after successful
  rendering; input failures use JSON on stdout. Check the status before using
  any output.

## Runtime authorization boundary

This package does not execute or authorize tools, validate real source
citations, redact secrets, or prevent prompt injection. A valid custom
template can still contain unsafe instructions. The safety flags are
declarations and the wording checks are not semantic policy verification.
Treat templates as reviewed configuration and substituted values as untrusted
data. Do not derive actual tool permissions from template text or variables.
Use OS and agent-level isolation, a deny-by-default independently configured
tool registry, separate approval checks for writes, and human review before
reliance. See [agent integration](docs/agent-integration.md).

## How this repository implements the safety issue

| Requirement | Implementation |
| ----------- | -------------- |
| Read-only defaults for documents and records | Templates instruct read-only work and citations; `tool_use_read_only` pattern; toolkit is pure, stdout only |
| Explicit approval before edits, uploads, comments, PRs | `tool_use_read_only` step 5 lists action/target/hash and waits; system prompts ask for approval; no self-approval in escalation rules |
| Audit logs for tool calls and generated outputs | Versioned JSON templates; deterministic render with id/version/safety/variables_used in JSON; save output for the matter (no built-in log) |
| Clear boundaries for privileged/confidential/personal data | Template instructions on minimal quoting; local-only processing; documented variable hygiene |

## Maintainer expectations

- Keep `safety` flags true and the "Not legal advice" wording in system prompts;
  validation enforces both.
- New templates need a kind, declared variables used in the body, and tests for
  valid + one invalid case.
- Change wording in a new `version`; keep ids stable.
- Keep templates deterministic and free of network/tool calls.
- Add a golden eval case when a bundled template's body changes.
