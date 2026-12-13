# The typing algorithm

How Natural Type Emulator decides *what* keys to press and *when*. The
normative requirements are in [SPEC-001](../specs/SPEC-001-timing-model.md)
(timing) and [SPEC-002](../specs/SPEC-002-error-model.md) (errors); this page
explains the model and where it comes from.

There is no single published "formula" for human typing. The model combines
well-established findings from typing research into a generative process.

## Overview

The text is turned into a **plan** up front: a list of actions
(`type c`, `backspace`, `pause`), each with the time since the previous key
press and how long the key is held. The plan is pure data, deterministic for a
seed, and can be previewed (`natural-type simulate --timeline`) before anything
is typed.

```text
for each position in the text:
    maybe pause (start of a word after punctuation / newline, or "thinking")
    with probability error_rate: make an error of a random applicable kind
    otherwise: type the right character
    if an error is pending and the typist notices it:
        pause, backspace back to the error, pause briefly, carry on from there
finally: rescale intervals to the requested WPM, fit key holds
```

## 1. Keystroke timing

### Base interval

Typing research counts one word as 5 characters, so at `wpm` words per minute
the mean interval between key presses is

```text
mean_interval = 60 / (wpm × 5) = 12 / wpm   seconds      (55 WPM → 218 ms)
```

### Distribution: ex-Gaussian

Inter-key intervals are strongly right-skewed: most are close to the typist's
pace, a few are much longer. The ex-Gaussian distribution (a Gaussian plus an
exponential) fits them well (Chukharev-Hudilainen 2014; heavy-tailed
log-normal fits in Almond et al. 2012 are similar). Each interval is

```text
interval = (N(μ, σ) + Exp(τ)) × digraph_factor × drift
τ = 0.30 × mean × v      μ = mean − τ      σ = 0.18 × mean × v
```

where `v` is `timing_variability` (0 gives a metronome).

### Digraph factors

The time to press a key depends on the previous one (Salthouse 1986, Dhakal et
al. 2018). Keys are mapped to fingers by standard touch typing on US QWERTY.

| Transition | Factor |
| --- | --- |
| same key again (`ll`) | × 0.90 |
| same finger, different key (`ed`) | × 1.35 |
| same hand, different finger | × 1.05 |
| alternating hands (`ej`) | × 0.85 |
| per row travelled | × (1 + 0.08 × rows) |
| character needs Shift (first of a run) | × 1.30 |
| number row | × 1.15 |
| first letter of a word | × 1.15 |
| character not on the layout (é, emoji) | × 1.60 |

### Rhythm drift

People speed up and slow down over a text. A slow AR(1) random walk on the log
speed gives that:

```text
d ← 0.97 · d + N(0, 0.04 · v)        drift = exp(d)
```

### Calibration

The factors above change the average pace, so after planning, all character
intervals are rescaled so that their mean is exactly `12 / wpm`
(REQ-TIM-001). Pauses and backspaces are not rescaled, so the **effective**
speed over a whole text (shown by `simulate`) is lower than the nominal WPM,
as it is for people.

### Key holds

Each key is held for a log-normal time around `key_hold` (85 ms by default),
but released before 80 % of the gap to the next press, so holds never delay
later keystrokes (REQ-TIM-008). The executor schedules presses on an absolute
timeline, so timer overhead does not accumulate (REQ-JOB-008).

## 2. Pauses

Pauses are log-normal (σ = 0.4) around a median, inserted before the first
character of the next word:

| After | Parameter | Default median |
| --- | --- | --- |
| `, ; :` | `punctuation_pause` | 0.25 s |
| `. ! ?` | `sentence_pause` | 0.6 s |
| newline | `paragraph_pause` | 1.2 s |
| any word, with probability `thinking_pause_probability` (3 %) | `thinking_pause` | 1.2 s |

Punctuation inside a word (`3.14`) does not trigger a pause.

## 3. Errors

### When

At each character, an error happens with probability `error_rate`, × 1.3 for
characters that need Shift and × 1.3 for the number row. Only characters on
the US QWERTY layout can be mistyped; others (accents, emoji, newline, tab)
are always typed verbatim.

### What: the Gentner–Grudin taxonomy

The LNR Typing Research Group (Gentner, Grudin et al., 1982–1983) classified
transcription-typing errors into substitutions, omissions, insertions,
transpositions and doublings. A **case** kind covers Shift-timing slips. The
kind is drawn by weight from those that apply at that point:

| Kind | Example (intended → typed) | Default weight |
| --- | --- | --- |
| substitution: adjacent key | `cat` → `vat` | 0.40 |
| omission | `cat` → `ct` | 0.17 |
| insertion: adjacent key next to the right one | `cat` → `cart` | 0.15 |
| transposition: next two characters swapped | `the` → `teh` | 0.13 |
| doubling | `cat` → `caat` | 0.08 |
| case: Shift released late / pressed late | `The` → `THe` / `the` | 0.07 |

"Adjacent" means physically adjacent on a staggered QWERTY keyboard (key
centres within 1.3 key widths), keeping the Shift state; letters are only
replaced by letters. Dhakal et al. (2018) found that slower typists make
relatively more substitutions and skilled typists relatively more insertions
and omissions; the `slow` and `fast` presets shift the weights that way.

### Noticing

After an error, the typist keeps typing the intended text. Before each
further keystroke they notice the error:

- with probability `detection_probability` (0.6) per keystroke, giving a
  geometric detection lag;
- with probability `word_boundary_detection` (0.7) right after finishing a
  word, since people re-read at word ends;
- always after `max_detection_lag` (5) keystrokes, or at the end of the text.

A fraction `uncorrected_error_rate` (default 0) of errors is never noticed and
stays in the output.

### Correcting

On noticing:

1. a **notice pause** (log-normal, median `notice_pause` = 0.35 s);
2. **backspace** once per character typed since the error, faster than normal
   typing (`backspace_speed` = 0.65 × the mean interval);
3. a short **re-orientation pause** (~0.6 × the mean interval);
4. **retype** from the error onward.

No new error is made until the typist is past the furthest point they had
reached, so corrections cannot cascade and planning always terminates
(REQ-ERR-008).

## Parameters

All fields of a profile (see [`profile.py`](../src/natural_type/profile.py)):

| Field | Default | Meaning |
| --- | --- | --- |
| `wpm` | 55 | Typing speed, words (5 chars) per minute |
| `timing_variability` | 1.0 | Spread of intervals; 0 = metronome |
| `error_rate` | 0.025 | Error probability per character |
| `uncorrected_error_rate` | 0 | Fraction of errors left in the text |
| `detection_probability` | 0.6 | Chance per keystroke of noticing an error |
| `max_detection_lag` | 5 | Errors are always noticed after this many keys |
| `word_boundary_detection` | 0.7 | Chance of noticing at the end of a word |
| `error_weights` | see above | Relative weights of each error kind |
| `punctuation_pause` | 0.25 s | Median pause after `, ; :` |
| `sentence_pause` | 0.6 s | Median pause after `. ! ?` |
| `paragraph_pause` | 1.2 s | Median pause after a newline |
| `thinking_pause_probability` | 0.03 | Chance of a pause before a word |
| `thinking_pause` | 1.2 s | Median thinking pause |
| `notice_pause` | 0.35 s | Median pause before correcting |
| `backspace_speed` | 0.65 | Backspace interval ÷ mean interval |
| `key_hold` | 0.085 s | Median key hold time |

## References

- Dhakal, V., Feit, A. M., Kristensson, P. O., Oulasvirta, A. (2018).
  *Observations on Typing from 136 Million Keystrokes.* CHI 2018.
  <https://userinterfaces.aalto.fi/136Mkeystrokes/>
- Gentner, D. R., Grudin, J. T., Larochelle, S., Norman, D. A., Rumelhart,
  D. E. (1983). *A Glossary of Terms Including a Classification of Typing
  Errors.* In W. E. Cooper (Ed.), Cognitive Aspects of Skilled Typewriting.
  Springer.
- Grudin, J. T. (1983). *Error Patterns in Novice and Skilled Transcription
  Typing.* In Cognitive Aspects of Skilled Typewriting. Springer.
  <https://doi.org/10.1007/978-1-4612-5470-6_6>
- Salthouse, T. A. (1986). *Perceptual, cognitive, and motoric aspects of
  transcription typing.* Psychological Bulletin, 99(3), 303–319.
- Chukharev-Hudilainen, E. (2014). *Pauses in spontaneous written
  communication: a keystroke logging study.* Journal of Writing Research,
  6(1), 61–84.
- Almond, R., Deane, P., Quinlan, T., Wagner, M., Sydorenko, T. (2012).
  *A Preliminary Analysis of Keystroke Log Data from a Timed Writing Task.*
  ETS Research Report RR-12-23.
- Card, S. K., Moran, T. P., Newell, A. (1980). *The keystroke-level model
  for user performance time with interactive systems.* CACM 23(7).
