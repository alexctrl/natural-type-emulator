# Specifications

This project is **specification-driven**. Every behaviour of the software is
first written down here as a numbered requirement, then covered by a test, and
only then implemented.

## Workflow

1. **Specify**: add or change a requirement in one of the `SPEC-*.md` files
   (or in [`openapi.yaml`](openapi.yaml) for the HTTP contract).
2. **Test**: write a test that verifies it and tag it with the requirement ID:

   ```python
   @pytest.mark.req("REQ-ERR-001")
   def test_rendered_plan_equals_input(): ...
   ```

3. **Implement** until the test passes.
4. **Release**: note the change in [`CHANGELOG.md`](../CHANGELOG.md).

`tests/test_traceability.py` enforces the link: the build fails if a
requirement marked `automated` has no test tagged with its ID, or if a test
names a requirement that does not exist.

## Requirement format

```markdown
### REQ-<AREA>-<NNN> — Short title

**Verification:** automated | manual

The requirement, written with "shall".
```

IDs are never reused. A withdrawn requirement keeps its heading and is marked
**Status: withdrawn**.

## Index

| Spec | Area | Prefix |
| --- | --- | --- |
| [SPEC-001](SPEC-001-timing-model.md) | Keystroke timing model | `REQ-TIM` |
| [SPEC-002](SPEC-002-error-model.md) | Typing errors and corrections | `REQ-ERR` |
| [SPEC-003](SPEC-003-job-execution.md) | Job execution on the host | `REQ-JOB` |
| [SPEC-004](SPEC-004-http-api.md) | HTTP API (+ [`openapi.yaml`](openapi.yaml)) | `REQ-API` |
| [SPEC-005](SPEC-005-web-ui.md) | Web UI | `REQ-UI` |
| [SPEC-006](SPEC-006-cli.md) | Command-line interface | `REQ-CLI` |

## Glossary

- **Plan**: the full, pre-computed list of actions (keystrokes, backspaces,
  pauses) that will type a given text. Plans are pure data and deterministic
  for a given seed.
- **Action**: one step of a plan: `type` a character, press `backspace`, or
  `pause`.
- **IKI** (inter-key interval): time from one key press to the next.
- **Hold** (dwell time): time a key stays pressed.
- **WPM**: words per minute, with the typing-research convention that one
  word = 5 characters, so the mean IKI at a given WPM is `12 / WPM` seconds.
- **Divergence point**: the first position where the text on screen stops
  matching the intended text because of an error.
- **Job**: one execution of a plan on the host keyboard.
