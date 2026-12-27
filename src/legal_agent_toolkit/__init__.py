"""Reusable prompt and pattern templates for legal operations agents.

- :func:`list_templates` - summaries of bundled templates.
- :func:`load_template` - load and validate one template.
- :func:`validate_template` - structured validation of a template dict.
- :func:`render_template` - fill ``{{variables}}`` and return text + metadata.

Templates are examples/patterns, not legal advice. Standard library only; no
network calls; no LLM calls.
"""

__version__ = "0.1.0"

DISCLAIMER = (
    "Template output is a starting pattern for legal-ops agents, not legal advice. "
    "A qualified human reviewer must check every draft before it is relied on."
)

__all__ = ["DISCLAIMER", "__version__"]
