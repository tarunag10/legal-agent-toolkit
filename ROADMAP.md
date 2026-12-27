# Roadmap

`legal-agent-toolkit` is a small, local-first starter kit. The goal is a useful MVP that a
legal technologist or developer can run offline and adapt, not a full product.

## MVP (0.1.x) - shipped

- Versioned JSON template library: two system prompts, a read-only tool-use pattern and two escalation/refusal rule sets.
- Validator enforcing id/kind/semver, declared vs used variables, safety flags, system-prompt disclaimer wording and human-escalation wording.
- Renderer with exact variable matching, text or JSON output, metadata and disclaimer.
- Custom template validation and rendering from JSON files; --vars-file support.
- CLI: `list`, `show`, `validate`, `render`.

See the README for usage and SAFETY.md for the safety model.

## Next (0.2.x)

- More example fixtures demonstrating edge cases, kept clearly labelled as
  examples rather than legal content.
- Schema export so the same specs can be served by an MCP server without
  duplicating definitions.
- Optional markdown report renderer alongside the JSON output (stdlib only).
- Broader invalid-input tests and property-style checks over offsets and
  hashing.

## Later (exploratory)

- Adapters for common document formats (plain text first; no binary parsing
  without tests).
- Pluggable redaction rules and jurisdiction-specific checklists, each with
  citations.
- A tiny stdio MCP server example built on the same registry (no new runtime
  dependencies).

## Non-goals

- Giving legal advice or asserting compliance.
- Network calls, databases, hosted services, or LLM calls at runtime.
- Replacing a document management system, e-discovery tool, or matter system.

## Contributing

Pick a small item, open an issue with a minimal example, and follow
CONTRIBUTING.md. PRs should include tests and (where relevant) eval cases.
