# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- Preserve the complete safety notice in successful text renders of custom
  templates without duplicating an authored standard notice; retain the
  existing JSON metadata contract.
- Share UTF-8 JSON loading across template and variable files; report encoding,
  parsing and input errors deterministically.
- Reject malformed placeholders, mismatched bundled ids, ambiguous selectors
  and invalid library input; report CLI syntax errors as JSON.
- Clarify that prompt safety declarations are not runtime authorization.

## [0.1.0] - 2026-12-27

### Added

- Versioned JSON template library: two system prompts, a read-only tool-use pattern and two escalation/refusal rule sets.
- Validator enforcing id/kind/semver, declared vs used variables, safety flags, system-prompt disclaimer wording and human-escalation wording.
- Renderer with exact variable matching, text or JSON output, metadata and disclaimer.
- Custom template validation and rendering from JSON files; --vars-file support.
- CLI: `list`, `show`, `validate`, `render`.

### Documentation

- Rewrote README with overview, install, usage, safety model, scope, and
  "not legal advice" notice.
- Added SAFETY.md, ROADMAP.md, CONTRIBUTING.md, SECURITY.md,
  CODE_OF_CONDUCT.md, AGENTS.md.
- Added issue templates, PR template, Dependabot config, and CI
  (Python 3.10-3.13 with ruff, pytest, and evals).

### Tests

- `pytest` suite covering happy paths, invalid input, and safety behaviour.
- Deterministic eval cases under `evals/` with a runner (no network, no LLM).
