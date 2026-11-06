# Team workflow

## Branches

| Member | Branch | Initial responsibility |
|---|---|---|
| Akul | `akul-project-setup` | Foundation and integration |
| Nihal | `nihal-data-pipeline` | Data engineering |
| Pranav | `pranav-analytics` | Analytics |
| Varun | `varun-dashboard` | Dashboard and API integration |

## Standard cycle

```text
assigned branch -> commit -> push -> pull request -> review -> main
```

Never push directly to `main`. After a pull request is merged, each member synchronizes their branch:

```powershell
git fetch origin
git switch <assigned-branch>
git merge origin/main
git push origin <assigned-branch>
```

Resolve merge conflicts with the affected module owner. Do not use force push or destructive history rewrites.

## Commit convention

- `feat:` new behavior
- `fix:` defect correction
- `docs:` documentation only
- `test:` tests only
- `chore:` tooling, dependencies or maintenance
- `refactor:` internal restructuring without intended behavior change

## Pull-request checklist

- Scope matches the assigned issue.
- Tests and commands are listed with results.
- Data source and transformations are documented.
- No credentials, sessions, private data or large generated files are committed.
- New analytics include metrics and limitations.
- Another member has reviewed the change.
