# Contributing

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

Try changes without typing anything:

```bash
natural-type simulate "Some text." --timeline --seed 1
natural-type serve --dry-run --token dev      # UI and API, keystrokes only recorded
```

## Spec-first workflow

Behaviour changes start in [`specs/`](specs/README.md):

1. Add or edit a requirement (`### REQ-AREA-NNN — Title` + `**Verification:**`).
   New IDs take the next free number; IDs are never reused.
2. For API changes, update [`specs/openapi.yaml`](specs/openapi.yaml) first.
3. Write tests tagged with `@pytest.mark.req("REQ-AREA-NNN")`.
4. Implement until `pytest` passes. `test_traceability.py` fails if an
   automated requirement has no test; `test_contract.py` fails if the API
   drifts from the OpenAPI file.
5. Add a line under **Unreleased** in [`CHANGELOG.md`](CHANGELOG.md).

Pure refactors and bug fixes that restore specified behaviour don't need a
spec change, but a bug fix should come with a test.

## Branches and commits

- `main` is always releasable; work on `feat/…`, `fix/…`, `docs/…` branches
  and open a pull request.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
  `feat(planner): …`, `fix(engine): …`, `docs: …`, `test: …`, `ci: …`,
  `chore: …`. Breaking changes use `feat!:` or a `BREAKING CHANGE:` footer.

## Releases

Versions follow [SemVer](https://semver.org/):

- **major**: incompatible API (`/api/v2`) or CLI changes;
- **minor**: new features, new requirements;
- **patch**: fixes.

To release:

1. Move **Unreleased** entries in `CHANGELOG.md` to a new version section.
2. Bump `__version__` in `src/natural_type/__init__.py`.
3. Commit `chore(release): vX.Y.Z`, tag `vX.Y.Z`, push the tag. The release
   workflow builds the package and creates the GitHub release.
