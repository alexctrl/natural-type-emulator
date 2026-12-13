# SPEC-001 — Keystroke timing model

Status: accepted · Since: 0.1.0

## Context

Human inter-key intervals (IKIs) are not constant. They are right-skewed, with
a long tail of slower transitions, and are well described by an
**ex-Gaussian** (Gaussian + exponential) or log-normal distribution
(Chukharev-Hudilainen 2014; Almond et al. 2012). Timing also depends on the
key pair (digraph): alternating hands is faster than reusing the same finger
(Salthouse 1986), shifted characters cost extra, and typists pause at word,
clause, sentence and paragraph boundaries.

See [docs/algorithm.md](../docs/algorithm.md) for formulas and references.

## Requirements

### REQ-TIM-001 — Speed is calibrated to the requested WPM

**Verification:** automated

The planner shall scale character keystroke intervals so that their mean
equals `12 / wpm` seconds (±1 %) for any plan with at least 10 character
keystrokes. Pauses and backspaces are excluded from this mean.

### REQ-TIM-002 — Intervals are variable and right-skewed

**Verification:** automated

With `timing_variability = 1`, character keystroke intervals shall be drawn
from a right-skewed distribution: over 2 000 keystrokes, the coefficient of
variation shall be at least 0.15 and the mean shall exceed the median.

### REQ-TIM-003 — Minimum interval

**Verification:** automated

No keystroke or backspace interval shall be shorter than 20 ms.

### REQ-TIM-004 — Digraph effects

**Verification:** automated

On average, a keystroke typed with the same finger as the previous one (on a
different key) shall take longer than a keystroke that alternates hands.

### REQ-TIM-005 — Shift cost

**Verification:** automated

On average, characters that need Shift shall take longer to type than their
unshifted counterparts.

### REQ-TIM-006 — Punctuation, sentence and paragraph pauses

**Verification:** automated

The planner shall insert a `pause` action before the first character of a
word that follows `, ; :` (punctuation pause), `. ! ?` (sentence pause) or a
newline (paragraph pause), the first time the typist reaches that point.
Punctuation inside a word (`3.14`, `e.g.`) shall not cause a pause. The median
sentence pause shall be longer than the median punctuation pause.

### REQ-TIM-007 — Thinking pauses

**Verification:** automated

At the start of a word, the planner shall insert a "thinking" pause with
probability `thinking_pause_probability`. With probability 0, no thinking
pauses shall appear.

### REQ-TIM-008 — Key hold time

**Verification:** automated

Every `type` and `backspace` action shall carry a key hold (dwell) time
between 20 ms and 300 ms. Because keys never overlap, the hold shall also be
at most 80 % of the time to the next key press (or 20 ms, if that is
longer), so holds never delay later keystrokes.

### REQ-TIM-009 — Determinism

**Verification:** automated

Planning the same text with the same profile and the same seed shall produce
an identical plan. Different seeds shall (in general) produce different plans.
