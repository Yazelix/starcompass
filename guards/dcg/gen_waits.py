#!/usr/bin/env python3
"""Build a lookaround-free version of starcompass.waits:self-matching-wait (eon-meta, 2026-11-28).

Why: the v1.0.0 pattern uses tempered tokens `(?:(?!X)[\\s\\S])*?` and negative lookaheads, so dcg runs it on
fancy-regex's backtracking VM. Every `until`/`while` in a long command (Python heredocs are full of them) starts a
scan to the end of the text, and dcg 0.17.2 stops at 100,000 steps and asks. A pattern with no lookaround,
backreference or atomic group is handed whole to the `regex` crate, which is linear and has no step limit.

Every lookaround is rewritten as a positive regular expression for the same language:
- "region with no `[;\\n]\\s*do\\b`" (and the `done` / `[;\\n&]` variant) as a small automaton over separator runs;
- "option token that is not exempt" (-A/-x letter clusters, --exact, --ignore-ancestors) by token shape;
- "next token after -f is not a bracket class" by listing what may come next instead.
The rule is split in two: the condition lookup (-wait) and the sleeping-loop lookup (-wait-body).

Usage: gen_waits.py OUT.yaml   (also prints both patterns). Standalone: belongs next to starcompass-waits.yaml.
"""
import sys

# No \b anywhere: dcg's parser rejects (?-u:...), and a Unicode \b pushes the regex crate off its DFA. Word
# edges are spelled out instead: a region always ends on a non-word character, and words are followed by one.
T = r"[^\s;&|]"           # one token character
W = "0-9A-Za-z_"           # ASCII word characters (a Unicode \\w makes every class that uses it huge)

def region_parts(seps, word):
    """Pieces of a text that never contains a separator from `seps` (regex fragments) followed by optional
    whitespace/separators and then `word` + \\b.
    - plain: one non-separator character;
    - hop: a separator run and a bare proper prefix of `word` (`; do` while looking for `done`); a hop must be
      followed by another separator run, so the prefix cannot be extended into `word` by plain characters;
    - piece: hops, then a run and text that does not spell `word` + non-word;
    - end: hops, then a run, or a run and text like piece that ends on a non-word character."""
    s = "".join(seps)
    run = rf"[{s}][\s{s}]*"
    pfx = "|".join(word[:k] for k in range(1, len(word)))
    hops = rf"(?:{run}(?:{pfx}))*"
    alts = [rf"[^{word[0]}\s{s}]"] + [rf"{word[:k]}[^{word[k]}{s}]" for k in range(1, len(word))] + [rf"{word}[{W}]"]
    nw = [rf"[^{W}\s{s}]"] + [rf"{word[:k]}[^{W}{word[k]}{s}]" for k in range(1, len(word))]
    plain = rf"[^{s}]"
    piece = rf"{hops}{run}(?:{'|'.join(alts)})"
    end = rf"{hops}{run}(?:{'|'.join(nw)})?"
    return plain, piece, end

def region(seps, word):
    """The whole region, empty or ending on a non-word character (a separator run, or one plain non-word
    character), so a word (pgrep, sleep) may follow it with the same edge as \\b."""
    plain, piece, end = region_parts(seps, word)
    s = "".join(seps)
    return rf"(?:(?:{plain}|{piece})*(?:{end}|[^{W}{s}]))?"

ALPHA = "abcdefghijklmnopqrstuvwxyz-"

def cls(chars):
    """A character class for a subset of ALPHA, written compactly."""
    out, run = [], []
    for c in ALPHA + "\0":
        if c in chars and c != "-":
            run.append(c); continue
        if run:
            out.append(run[0] if len(run) == 1 else f"{run[0]}-{run[-1]}" if len(run) > 2 else "".join(run))
            run = []
    return "[" + "".join(out) + ("-" if "-" in chars else "") + "]"

def not_words(*words):
    """A long-option body over [a-z-]* that is not exactly one of `words` (the caller ends the token)."""
    A = cls(ALPHA)
    firsts = {w[0] for w in words}
    alts = ["", cls(set(ALPHA) - firsts) + A + "*"]
    for w in words:
        assert sum(x[0] == w[0] for x in words) == 1, "words must differ in their first letter"
        for k in range(1, len(w)):
            alts.append(w[:k])                                   # proper prefix, whole token
            alts.append(w[:k] + cls(set(ALPHA) - {w[k]}) + A + "*")   # differs at position k
        alts.append(w + A + "+")                                 # longer than w
    return "(?:" + "|".join(alts) + ")"

# An option token that does not exempt the lookup. Exempt: an all-letter cluster with A or x, --exact,
# --ignore-ancestors (the v1.0.0 lookahead's list).
NOX = r"[a-wyzB-Z]"
N = ("-(?:" + "|".join([
    rf"{NOX}*",                                       # -  -f  -u  -lf   (letters, no A/x)
    rf"[a-zA-Z]+[^\sa-zA-Z;&|]{T}*",                  # -f0  -d,  -u=me  (letters then a non-letter)
    rf"[^\sa-zA-Z;&|\-]{T}*",                         # -0  -9
    r"-" + not_words("exact", "ignore-ancestors"),    # --full  --pidfile  (long options except the exempt two)
    rf"-[a-z-]*[^\sa-z;&|-]{T}*",                     # --pidfile=/x  --ü   (any other long-option shape)
]) + ")")
F_NOEX = rf"(?:-{NOX}*f{NOX}*|--full)"               # -f / --full that does not itself exempt (not -fx, -Af)
F_ANY = r"(?:-[a-zA-Z]*f[a-zA-Z]*|--full)"
OPT = rf"-{T}*"
# What may follow the -f token and its trailing options: anything except a bracket-class pattern.
NEXT_END = r"\s*(?:[;&|]|$)"
NEXT_TOK = r"\s+(?:[^\s;&|\-\x22\x27\[]|[\x22\x27][^\[])"
NEXT_ADJ = rf"[^{W}\s;&|]"                              # -f'x' : old \b then no \s, so not exempt
LEAD = rf"(?:\s+{N})*"

def look(after_tok, adj_tail=""):
    """pgrep/pkill with an -f token that is not exempt, plus what follows. `after_tok` is what may follow a
    complete token; directly after the -f token, a non-word character may also follow (old `\\b`, no space)."""
    nxt = f"(?:{after_tok})"
    adj = f"{NEXT_ADJ}{adj_tail}"                    # `adj_tail`: what must follow the adjacent character
    # Case 1: -f inside the leading option run; the whole run must be non-exempt.
    c1 = rf"{LEAD}\s+{F_NOEX}(?:(?:\s+{N})+{nxt}|{nxt}|{adj})"
    # Case 2: -f after an argument; only the leading run (before the first argument) can exempt.
    c2 = rf"{LEAD}\s+[^\s;&|\-]{T}*(?:\s+{T}+)*?\s+{F_ANY}(?:(?:\s+{OPT})+{nxt}|{nxt}|{adj})"
    return rf"(?:pgrep|pkill)(?:{c1}|{c2})"          # c1/c2 start with \s+, the closing edge

START = (rf"(?:^|[;&|({{\n]|(?:^|[^{W}])(?:do|then|else)\s|\s-[a-zA-Z]*c\s+[\x22\x27])\s*(?:until|while)\s")
IN_COND = region([r"\n", ";"], "do")
NO_DONE = region([r"\n", ";", "&"], "done")
SLEEP_END = rf"sleep(?:[^{W}]|$)"

# Separator-aware NEXT for the body rule: the sleep search continues after the lookup, so a separator after the
# lookup must not hide a `; done` (it is consumed here as the start of a NO_DONE separator run).
_, done_sep_piece, done_sep_end = region_parts([r"\n", ";", "&"], "done")
# A separator after the lookup is consumed only as a checked piece (run + text that does not spell `done`).
NEXT_BODY = rf"{NEXT_TOK}|\s*\||\s*{done_sep_piece}"

NEXT_STOP = rf"{NEXT_END}|{NEXT_TOK}"
P_COND = rf"{START}{IN_COND}{look(NEXT_STOP)}"
SLEEP_MID = rf"sleep(?:[^{W}\n;&]|{done_sep_piece})"   # a separator after sleep starts a checked run
# Either sleep comes before the lookup, or after it: then the lookup's tail either continues as a checked region
# up to sleep, or is followed by separators and sleep itself (`pgrep -f x;\nsleep 1`).
P_BODY = (rf"{START}{NO_DONE}(?:{SLEEP_MID}{NO_DONE}{look(NEXT_STOP)}"
          rf"|{look(rf'(?:{NEXT_BODY}){NO_DONE}{SLEEP_END}|\s*{done_sep_end}{SLEEP_END}', NO_DONE + SLEEP_END)})")

HEADER = """# Starcompass dcg pack: a wait loop must not match itself (AP-PROOF-001, ap-lll).
# A wait's shell carries its whole command line, so a `pgrep -f` or `pkill -f`
# lookup that polls inside an `until`/`while` loop finds the waiter itself and
# the loop never ends. skills/install.sh links this file into
# ~/.config/dcg/packs/, and dcg loads it through `custom_paths` in its config.
#
# The rule finds a lookup before the loop's `do`, or before `done` in a loop
# that sleeps. It starts at a loop keyword in command position and ends only at
# `do` or `done` in command position, so a loop quoted as data passes. README.md
# "Guards" lists the exempt lookups and what the pack misses and over-blocks."""
EXPL = """    explanation: >-
      The shell running the loop carries the whole command, pattern included, so
      `pgrep -f` or `pkill -f` inside the loop finds the waiter itself. In a
      separate command, list candidates with `pgrep -af <pattern>` and pick the
      target's PID from the printed command lines; then wait on that PID with a
      bound:
      `timeout 600 bash -c 'while kill -0 <pid> 2>/dev/null; do sleep 1; done'`.
      Or wait on the port, file, or artifact the run produces, also under
      `timeout`."""

def yq(p):
    return "'" + p.replace("'", "''") + "'"

def build():
    return f"""{HEADER}
#
# v1.1.0 (2026-11-28): the same rule without lookarounds, so dcg matches it with the linear `regex` engine
# instead of the backtracking one, which hit dcg's 100000-step limit on long commands and asked instead of
# deciding. Split in two: -wait finds the lookup before the loop's `do`; -wait-body finds it in a loop that
# sleeps before its `done`. Generated by gen_waits.py (next to this file); edit that, not these strings.
id: starcompass.waits
name: Starcompass waits
version: 1.1.0
description: Blocks wait loops that match their own command line
keywords: [pgrep, pkill]
destructive_patterns:
  - name: self-matching-wait
    pattern: {yq(P_COND)}
    severity: high
    description: This wait loop matches its own command line, so it never ends.
{EXPL}
  - name: self-matching-wait-body
    pattern: {yq(P_BODY)}
    severity: high
    description: This wait loop matches its own command line, so it never ends.
{EXPL}
"""

if __name__ == "__main__":
    open(sys.argv[1], "w").write(build())
    print("P_COND", len(P_COND)); print(P_COND); print("P_BODY", len(P_BODY)); print(P_BODY)
