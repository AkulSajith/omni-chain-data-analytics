# Contributing

## Branch policy

- Do not push directly to `main`.
- Work only on your assigned branch unless the team agrees otherwise.
- Synchronize with `origin/main` before starting a new task.
- Never force-push a shared branch.

## Before a pull request

1. Run `git status` and review `git diff`.
2. Run `ruff check .` and `pytest`.
3. Run `npm test` inside `whatsapp_gateway` when Node files change.
4. Confirm no secrets, personal data, databases or generated artifacts are staged.
5. Use a focused commit message such as `feat: add retail ETL validation`.

## Pull requests

A pull request must describe the problem, implementation, test evidence, data assumptions and known limitations.
At least one teammate should review it before merge. Analytical changes must include evaluation metrics and must
not present estimates, LLM output or synthetic values as observed facts.
