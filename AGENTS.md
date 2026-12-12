# Development instructions

- Use English for code, comments, documentation, and commit messages.
- Use Python type hints for public functions.
- Prefer simple, modular, testable implementations.
- Use uv for dependency management and pathlib for filesystem operations.
- Never commit credentials or unapproved third-party datasets.
- Never bypass authentication, access controls, or anti-bot mechanisms.
- Verify data-source permissions before implementing automated collection.
- Do not invent source schemas, data, or analytical results.
- Clearly distinguish verified facts, assumptions, and hypotheses.
- Preserve data provenance and reproducibility.
- Do not implement future phases without explicit approval.
- Run linting and tests after changes.
- Update relevant documentation when making architectural decisions.

## Project Language and Internationalization Policy

- Apply this policy in all implementation phases. Use clear, professional English for all project-authored content and keep terminology consistent across code, documentation, reports, and interfaces.
- Use English for code identifiers, comments, docstrings, TODOs, FIXMEs, type descriptions, configuration, tests and assertions, notebook explanations, technical and API documentation, Git commit messages, pull request descriptions, CI/CD messages, and development scripts.
- Use English for project-authored CLI help and prompts, errors, warnings, validation and log messages, progress and status messages, generated reports, API messages, dashboard and chart text, and future AI system prompts and default Agent responses.
- Preserve multilingual source data and provenance, including original names, identifiers, fields, JSON keys and values, upstream errors, Unicode strings, raw snapshots, and hashes. Preserve intentional Unicode and multilingual test fixtures.
- Use UTF-8 for project-authored text where supported. Accept valid Unicode input and keep language preferences independent of data encoding, currency, timezone, and regional formatting.
- Use English as the default and fallback for future user interfaces. Allow room for additional languages when needed and avoid localization dependencies, services, or abstractions before there is a concrete requirement.
