# SPEC-002 — Typing errors and corrections

Status: accepted · Since: 0.1.0

## Context

The classic typing-error taxonomy (Gentner, Grudin et al., LNR Typing
Research Group, 1982–1983) distinguishes **substitution**, **omission**,
**insertion**, **transposition** and **doubling** errors. Substitutions
overwhelmingly hit a physically adjacent key. Large-scale data (Dhakal et al.,
CHI 2018, 136 M keystrokes) shows that typists correct most errors with
backspace soon after making them, and that slower typists make relatively
more substitutions while skilled typists make relatively more insertions and
omissions.

The model here: at each position an error happens with probability
`error_rate`; its kind is drawn from `error_weights` among the kinds that
apply. The typist keeps going for a few keystrokes (the **detection lag**),
notices, pauses, backspaces to the divergence point and retypes.

## Requirements

### REQ-ERR-001 — Final text is exact

**Verification:** automated

When `uncorrected_error_rate = 0`, applying all actions of a plan to an empty
text field (`type` appends a character, `backspace` removes the last one)
shall produce exactly the input text, for any input, including Unicode
characters, newlines and tabs. Line endings (`\r\n`, `\r`) are normalised to
`\n` before planning, because one Enter key press produces one line break.

### REQ-ERR-002 — No errors when the error rate is zero

**Verification:** automated

When `error_rate = 0`, a plan shall contain no errors and no backspaces, and
its `type` actions shall spell the input exactly once, in order.

### REQ-ERR-003 — Error frequency

**Verification:** automated

The number of errors introduced shall be about `error_rate` × the number of
eligible characters: within ±30 % over a 5 000-character text.

### REQ-ERR-004 — Error taxonomy

**Verification:** automated

The planner shall support these error kinds, each used only where it applies:

| Kind | Intended | Typed | Applies when |
| --- | --- | --- | --- |
| `substitution` | `c` | adjacent key | `c` has neighbours on the layout |
| `omission` | `c` | nothing | `c` is on the layout |
| `insertion` | `c` | `c` + adjacent key, or adjacent key + `c` | `c` has neighbours |
| `transposition` | `c d` | `d c` | `d` is the next character, on the layout, and `d ≠ c` |
| `doubling` | `c` | `c c` | `c` is a letter or digit |
| `case` | `Th` | `TH`, or `T` → `t` | `c` is an upper-case letter |

A kind whose weight is 0 shall never be produced.

### REQ-ERR-005 — Adjacent keys on US QWERTY

**Verification:** automated

Substitutions and insertions shall use keys physically adjacent to the
intended key on a US QWERTY keyboard, and shall keep the intended key's Shift
state (a mistyped `A` becomes an upper-case neighbour such as `S`). For
letters, only letter neighbours are used.

### REQ-ERR-006 — Detection lag

**Verification:** automated

Each corrected error shall be detected after at most `max_detection_lag`
further keystrokes, or when the end of the text is reached, whichever comes
first. Detection is also likely at a word boundary
(`word_boundary_detection`).

### REQ-ERR-007 — Correction behaviour

**Verification:** automated

On detection, the plan shall contain, in order: a `pause` (noticing the
error), exactly as many `backspace` actions as there are characters typed
since the divergence point, an optional short re-orientation pause, and then
the retyped text. The mean backspace
interval shall be shorter than the mean character interval.

### REQ-ERR-008 — Errors do not overlap and planning terminates

**Verification:** automated

No new error shall be introduced while another is pending detection, nor
before the typist has passed the furthest point reached before the last
correction. Planning therefore always terminates, even at `error_rate` = the
maximum allowed value.

### REQ-ERR-009 — Uncorrected errors

**Verification:** automated

With `uncorrected_error_rate = 1`, errors shall never be corrected: the plan
shall contain no backspaces, and the rendered text shall differ from the input
whenever at least one error was introduced.

### REQ-ERR-010 — Characters outside the layout are typed verbatim

**Verification:** automated

Characters not on the US QWERTY layout (for example `é`, `ç`, `€`, emoji) and
control characters (newline, tab) shall never be the subject of an error;
they are typed exactly as given.
