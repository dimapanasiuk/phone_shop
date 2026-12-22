---
name: speckit-kickoff
description: >-
  Runs the full Spec Kit pipeline up to, but not including, implementation:
  constitution, specify, clarify, plan, checklist, tasks, and analyze.
  Use when the user invokes speckit-kickoff, kickoff, кикофф, кик офф,
  or asks to run every Spec Kit skill before implement.
disable-model-invocation: true
argument-hint: "<feature description> [tech stack / plan notes]"
compatibility: Requires spec-kit project structure with .specify/ and .cursor/skills/speckit-*
---

# Spec Kit Kickoff

Run every Spec Kit skill that comes **before** `/speckit-implement`. Stop when the feature is ready to implement. Do **not** write application code, do **not** run `/speckit-implement`, and do **not** run `/speckit-converge`.

## User Input

```text
$ARGUMENTS
```

Treat `$ARGUMENTS` as the feature brief. If it is empty, stop and ask for a feature description. Do not invent the product.

## Hard rules

- Execute child skills **in order**. Finish one skill completely before starting the next.
- For each step, **read that skill's `SKILL.md` from disk and follow it**. Do not work from memory.
- Pass the relevant slice of `$ARGUMENTS` into the child skill as its user input.
- If a child skill must wait for the user (clarifying questions, constitution gaps, review gates), **pause the kickoff**, ask, then resume from the same step after the answer.
- Do not skip optional Spec Kit skills. Kickoff includes clarify, checklist, and analyze.
- Do not mark custom checklist items `[x]`. Those belong to the reviewer.
- `/speckit-analyze` is read-only. After it finishes, report findings and stop. Apply remediations only if the user explicitly asks.
- If analyze reports **CRITICAL** issues, do not suggest implement until they are resolved.

## Pipeline

Copy this checklist and keep it updated in the reply:

```text
Kickoff Progress:
- [ ] 1. /speckit-constitution
- [ ] 2. /speckit-specify
- [ ] 3. /speckit-clarify
- [ ] 4. /speckit-plan
- [ ] 5. /speckit-checklist
- [ ] 6. /speckit-tasks
- [ ] 7. /speckit-analyze
- [ ] STOP before /speckit-implement
```

### 1. Constitution — `.cursor/skills/speckit-constitution/SKILL.md`

- If `.specify/memory/constitution.md` still contains template placeholders such as `[PROJECT_NAME]` or `[PRINCIPLE_1_NAME]`, run constitution now.
- Infer principles from the current repo (`README.md`, `pyproject.toml`, existing layers) when the user did not supply them.
- If a ratified constitution already exists and the user did not ask to change it, skip rewriting and continue.

### 2. Specify — `.cursor/skills/speckit-specify/SKILL.md`

- Feature description = the kickoff `$ARGUMENTS` (what/why, not the stack).
- Complete specify, including the requirements quality checklist.
- If specify stops on `[NEEDS CLARIFICATION]` questions, wait for the user, then finish specify before step 3.

### 3. Clarify — `.cursor/skills/speckit-clarify/SKILL.md`

- Always run, even if specify already resolved its own clarification markers.
- Ask one clarify question at a time, as that skill requires.
- If clarify finds no critical ambiguities, record that and continue.

### 4. Plan — `.cursor/skills/speckit-plan/SKILL.md`

- Plan input = tech stack and architecture notes from `$ARGUMENTS` when present.
- If the user gave no stack, infer it from the existing project (FastAPI, `src/api → services → models`, Postgres, Alembic, uv) and state those assumptions in the plan.
- Resolve `NEEDS CLARIFICATION` items in research before leaving this step.

### 5. Checklist — `.cursor/skills/speckit-checklist/SKILL.md`

- Always generate a requirements-quality checklist for the current feature.
- If `$ARGUMENTS` does not name a checklist domain, derive the focus from the spec (for this backend: API/requirements quality).
- Leave generated items unchecked.

### 6. Tasks — `.cursor/skills/speckit-tasks/SKILL.md`

- Generate `tasks.md` from the current spec and plan.
- Do not start implementing any task.

### 7. Analyze — `.cursor/skills/speckit-analyze/SKILL.md`

- Run the cross-artifact analysis.
- Output the report. Do not edit files.
- Ask whether the user wants remediation suggestions. Do not apply them unless asked.

## Resume

If some artifacts already exist for the active feature:

- Reuse a completed artifact only when it matches the current kickoff brief.
- Restart from the first missing or stale step.
- If the user asks to redo kickoff from scratch, rerun from constitution/specify as appropriate.

## Done When

- [ ] Steps 1–7 completed or constitution skipped because it was already ratified
- [ ] `spec.md`, `plan.md`, and `tasks.md` exist for the active feature
- [ ] Analyze report delivered
- [ ] Implementation has **not** started
- [ ] User is told the next command is `/speckit-implement` and that it was intentionally not run
