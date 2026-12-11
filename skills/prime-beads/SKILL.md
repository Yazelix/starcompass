---
name: prime-beads
description: Audit and refine Beads planning before implementation by rereading AGENTS.md, reviewing every relevant bead carefully, checking whether each bead and dependency makes sense, and revising Beads only through the project's Beads CLI (`bd` or `br`). Keeps each bead small enough to finish in one fresh agent session, turning bigger work into an epic of child beads. Use when the user asks to review, optimize, restructure, improve, split, or sanity-check beads, issues, dependencies, acceptance criteria, scope, or plan-space before coding. Prefer `br` when the project does not clearly specify `bd`.
---

# Prime Beads

## Overview

Operate in plan space before implementation. Reread the repo rules, inspect the bead set with care, and use the selected Beads CLI as the only mutation surface for issue content and dependencies.

## CLI Selection

Use the Beads CLI that belongs to the project:

- Prefer explicit repo instructions in `AGENTS.md`, README, or Beads-generated guidance.
- If the repo clearly uses `bd`, use `bd`.
- If the repo clearly uses `br`, use `br`.
- If both are available or the project is ambiguous, use `br`.
- Keep the selected command in a shell variable mentally, such as `<beads>`, and do not mix CLIs in one pass unless a repo instruction requires it.

## Non-Negotiables

- Reread every applicable `AGENTS.md` before judging or changing beads so the workflow rules are fresh.
- Use only the selected Beads CLI commands to create, update, close, or link beads. Do not edit `.beads/` files directly.
- Do not use ad-hoc markdown TODOs, separate memory files, or issue comments as substitutes for Beads planning.
- Serialize Beads CLI commands unless the repository explicitly supports concurrent Beads access.
- Do not oversimplify by deleting necessary scope, acceptance criteria, edge cases, user-visible behavior, or features.
- Do not lose functionality. If simplifying a bead, preserve the real user outcome and make removed scope explicit.

## Bead Size

Judge and fix bead size by the Bead Size rule in the `create-beads` skill (`../create-beads/SKILL.md`): each implementation bead fits one fresh agent session, and bigger work becomes an epic of self-contained child beads (`<beads> create --parent <epic-id> ...`).

## Workflow

1. Read applicable `AGENTS.md` files completely.
2. Select the Beads CLI for this repository using the CLI Selection rules.
3. Run the repository's preferred Beads context commands:
   - For `br`: `br list --status open --limit 0 --json`, `br ready --limit 50 --json`, `br status` or `br info`, and targeted `br show <id>` calls.
   - For `bd`: `bd prime`, `bd ready`, and targeted `bd show <id>` calls.
4. Identify the bead set in scope:
   - all beads the user named
   - open beads relevant to the requested work
   - parent, child, blocker, and dependency beads needed to understand the plan
5. Review each bead systematically:
   - Does the title describe a real outcome?
   - Does the description explain the current problem clearly?
   - Are acceptance criteria concrete and verifiable?
   - Is the scope neither too broad nor artificially narrow? Does it fit one fresh session under the Bead Size rule?
   - Are dependencies directionally correct and complete?
   - Are priority, type, labels, and status appropriate?
   - Are hidden migration, compatibility, docs, tests, or validation needs captured?
   - Is there any lost feature, user workflow, or edge case?
6. Improve the plan while it is cheap:
   - split beads that bundle unrelated work
   - turn beads too big for one session into epics with child beads
   - merge or close duplicates
   - clarify acceptance criteria and verification paths
   - add missing blockers or parent-child relationships
   - record important design decisions or rejected alternatives
   - adjust priority only when the evidence supports it
7. Apply changes with the selected Beads CLI only:
   - `<beads> update <id> ...` for text, status, priority, type, or labels
   - `<beads> create ...` for missing work
   - `<beads> close <id> ...` for duplicates or obsolete beads, using the CLI's supported reason/comment flags when available
   - `<beads> dep add ...` or the repo's documented dependency command for relationships
8. Re-read the changed beads with `<beads> show` or equivalent and verify the graph still makes sense.
9. Summarize what changed and what remains intentionally unchanged.

## Whole-Backlog Mode

Use when the open backlog is too big to review in one pass, or when beads are created faster than they are closed. The goal is a backlog where every open bead is real, unique, correctly bucketed and not already done.

1. Export every open and in-progress bead with full records, plus two indexes: all open beads (id, status, priority, bucket, type, title) and closed or deferred beads (id, status, title). Read-only.
2. Group by topic. Put each bead in one group by its first matching topic label. Split any group over about 150 beads in two, sorted by title. Topic groups keep duplicates side by side.
3. Review one group at a time, smallest first, each in a fresh session. For every bead, write exactly one line: id, action, target, evidence, confidence. Actions:
   - close-done: the code already does it (cite commit or file:line). Close a bug only with proof the fix is in the code.
   - close-obsolete: about code, tools or plans that no longer exist.
   - merge: duplicate, name the surviving bead.
   - close-absorbed: an open epic or larger bead covers it fully.
   - drop-idea: an old idea nobody picked. The owner decides.
   - rebucket: wrong or missing bucket.
   - keep.
   No close without concrete evidence. Beads already tagged for the next release only get close-done or merge. Close an epic only when every child is closed.
4. Cross-check each group with a second, fresh reviewer that did not write the lines (agree, disagree, unsure).
5. Apply only the lines both agree on, through the Beads CLI, each with a comment citing the evidence. Closing is reversible.
6. Send the owner the group's drop-idea lines, and anything touching release beads, as one numbered list they can answer like "1-40 ok, except 12".
7. Record per group: closed, merged, rebucketed, kept, sent to owner.
8. Tag every bead that stays open with its group as one subject label (for Eon: subject:agents, rune, venus-ui, orbit, runtime-cli, testing-bench, platform-tooling, site-docs-research, other). New beads get a subject when filed.

Keep new ideas out of the bead graph by default. Hold them in one ideas list and create beads only when an idea is picked for work.

## Quality Bar

A good bead plan makes implementation easier without deciding implementation prematurely. It should clarify user value, sequencing, dependencies, verification, and risk.

Favor plan quality over task count. However, do not collapse distinct features, failure modes, migrations, or validation requirements just to make the graph look smaller.

Prefer source-of-truth planning in Beads over long chat memory. If a decision will matter later, put it in the bead or linked contract using the selected Beads CLI.

## Final Response

Report:

- which beads were inspected
- which beads were revised, created, closed, or linked
- why the revisions improve the plan
- what risks, open questions, or implementation constraints remain
- any changes intentionally not made to avoid losing functionality
