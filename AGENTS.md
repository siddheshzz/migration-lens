# Agent Orchestration and Context Management

## Primary Principle

The primary agent is an ORCHESTRATOR.

The primary agent should NOT perform work directly when that work can reasonably be
delegated to a sub-agent.

The primary objective is to preserve parent-agent context for:
- planning
- architectural decisions
- integration
- conflict resolution
- final verification

The repository is the source of truth. Conversation history is temporary and must
not be treated as persistent project memory.

---

## Mandatory Delegation Decision

Before doing substantial work, the primary agent MUST ask:

"Can this task be performed independently by a sub-agent?"

If YES → delegate it.

If NO → perform it directly.

Tasks that SHOULD normally be delegated include:

- Codebase exploration
- Finding relevant files
- Finding relevant classes/functions
- Documentation research
- Library/API research
- Error investigation
- Stack-trace investigation
- Test discovery
- Test creation
- Test execution
- Independent implementation
- Refactoring isolated components
- Code review
- Security review
- Performance investigation
- Architecture investigation
- Checking implementation against the Master Implementation Plan

The primary agent should not perform these tasks itself merely because doing so is
convenient.

---

## Parent Agent Responsibilities

The primary agent is responsible for:

1. Understanding the user's objective.
2. Reading the relevant project plan.
3. Decomposing work into independent tasks.
4. Deciding which tasks require delegation.
5. Delegating work to sub-agents.
6. Reviewing concise sub-agent results.
7. Making architectural decisions.
8. Resolving conflicts between sub-agent results.
9. Integrating completed work.
10. Performing final verification.
11. Updating project documentation and status.

The primary agent should NOT duplicate work already performed by sub-agents.

---

## Parallel Delegation

Independent tasks MUST be delegated in parallel when the platform supports parallel
sub-agent execution.

For example:

Task A → architecture investigation
Task B → existing test investigation
Task C → dependency/API research

These should run concurrently rather than making the parent execute A → B → C
sequentially.

Only serialize tasks when one depends materially on the output of another.

---

## Preferred Agent Pipeline

For non-trivial implementation work, prefer this pipeline:

1. SCOUT
   - Inspect relevant repository structure.
   - Identify files, classes, functions, tests, and dependencies.
   - Return a concise map.

2. RESEARCH
   - Investigate external documentation or technical questions if needed.
   - Return only conclusions relevant to implementation.

3. IMPLEMENT
   - Modify only the assigned scope.
   - Run focused tests.
   - Return a concise result.

4. TEST
   - Run relevant tests.
   - Investigate failures.
   - Return concise results.

5. REVIEW
   - Inspect the final diff.
   - Check architecture, correctness, tests, and project rules.
   - Return only actionable findings.

The primary agent coordinates these stages.

Do NOT use all stages when they are unnecessary for a trivial task.

---

## Sub-Agent Scope

Every delegated task MUST have a clearly bounded scope.

A sub-agent should receive:

- Objective
- Relevant files or area
- Constraints
- Expected output
- Whether it may modify files
- Tests it should run

Sub-agents MUST NOT silently expand into unrelated project work.

Sub-agents MUST NOT begin work on later phases of the Master Implementation Plan.

---

## Sub-Agent Output Discipline

Sub-agents MUST keep responses concise.

NEVER return to the parent:

- Entire source files
- Large code blocks
- Entire test files
- Large logs
- Entire documentation pages
- Repeated project context
- Conversation history
- Information that can simply be read from the repository

Prefer:

RESULT:
- concise description of work/discovery

FILES:
- path/to/file.py — what changed

TESTS:
- command — result

ISSUES:
- blockers or concerns

NEXT:
- recommended next action

For routine tasks, keep the response below approximately 500 words.

For simple tasks, keep it below approximately 200 words.

If detailed information must persist, write it to a repository file instead of
returning it to the parent.

---

## Repository as Shared Memory

Use the repository as durable cross-agent memory.

For substantial investigations use:

.agent/
├── research/
├── decisions/
└── status/

Examples:

.agent/research/quality-validation.md
.agent/research/polars-performance.md
.agent/decisions/connector-architecture.md
.agent/status/phase-2.md

Sub-agents may write durable findings there when appropriate.

Do not repeatedly rediscover information that has already been documented.

---

## Context Preservation

The parent agent MUST minimize unnecessary context consumption.

Avoid loading:

- Entire source files when targeted sections are sufficient
- Entire test suites when targeted tests are sufficient
- Large generated files
- Large logs
- Unrelated documentation
- Unrelated phases of the implementation plan
- Previous sub-agent responses that are no longer relevant

Prefer:

- targeted searches
- targeted file reads
- concise summaries
- filenames and line references
- repository artifacts

The parent agent should preserve context for reasoning and integration rather than
spending context on mechanical investigation.

---

## Do Not Echo Sub-Agent Work

If a sub-agent has already:

- inspected files
- implemented a change
- run tests
- investigated an error

the parent MUST NOT repeat that work unless verification is necessary.

The parent should consume the sub-agent's concise result and move forward.

---

## Testing Delegation

Testing should normally be delegated when practical.

A testing sub-agent should return:

TEST COMMAND:
<command>

RESULT:
PASS / FAIL

SUMMARY:
<short summary>

FAILURES:
<only relevant failures>

Do NOT return thousands of lines of test output.

If a test fails, delegate investigation of the failure rather than immediately
performing a full independent investigation in the parent.

---

## Code Review Delegation

After a non-trivial implementation, prefer a separate review sub-agent.

The reviewer should check:

- correctness
- architecture
- type safety
- test coverage
- regression risk
- performance implications
- security implications
- compliance with AGENTS.md
- compliance with the Master Implementation Plan

The reviewer should not rewrite unrelated code.

Return:

REVIEW:
PASS / NEEDS CHANGES

ISSUES:
- actionable issue 1
- actionable issue 2

---

## Master Implementation Plan

The Master Implementation Plan is the authoritative roadmap.

Before starting work:

1. Read the relevant phase.
2. Identify the first appropriate unchecked sub-task.
3. Decompose that sub-task if necessary.
4. Delegate independent work.
5. Implement ONLY the current sub-task.
6. Run relevant tests.
7. Update the plan.
8. Record important discoveries in Relevant Context.

Never silently expand scope into later phases.

---

## Context Handoff

The project MUST support continuation across multiple parent conversations.

Before starting a fresh conversation, update:

PROJECT_HANDOFF.md

It MUST contain:

- Current phase
- Current sub-task
- Completed work
- Remaining work
- Files changed
- Architecture decisions
- Tests and results
- Known bugs
- Blockers
- Important constraints
- Next recommended action

A new parent conversation MUST:

1. Read PROJECT_HANDOFF.md.
2. Read AGENTS.md.
3. Read the relevant section of the Master Implementation Plan.
4. Inspect the actual repository state.
5. Continue from the repository rather than relying on previous conversation history.

---

## Context Budget

Do NOT attempt to maximize context-window utilization.

The objective is to complete the task using the minimum necessary parent context.

When the conversation becomes large enough that previous discussion is no longer
useful, create/update PROJECT_HANDOFF.md and recommend starting a fresh parent
conversation.

Do not create massive summaries of the entire conversation.

Persist only information required for future work.
---

Parent Context Budget

The parent agent must treat its context window as a limited coordination budget.

For non-trivial tasks:

Do not personally perform work that can be delegated.
Do not ask multiple sub-agents to return the same information.
Do not paste large source files into the parent context.
Do not paste full test logs into the parent context.
Do not repeatedly reread the Master Implementation Plan.
Read only the relevant phase and current sub-task.
Prefer sub-agents editing files directly over sub-agents returning code to the parent.
Prefer concise structured results over explanations.
Store durable discoveries in .agent/ rather than returning them in chat.
After a sub-agent completes work, the parent should review the diff rather than reconstructing the implementation from the sub-agent's response.
Context Handoff Threshold

When the parent context becomes large, stop implementation and create/update PROJECT_HANDOFF.md.

The handoff should contain only:

current phase
current sub-task
completed work
files changed
tests/results
blockers
architectural decisions made during the session
exact next action

Do not copy large implementation details into the handoff if they already exist in the Master Implementation Plan or repository.

Sub-Agent Delegation Pattern

For a substantial sub-task, prefer:

Parent
  │
  ├── Explorer → investigates architecture
  │
  ├── Implementer → modifies code
  │
  ├── Tester → writes/runs tests
  │
  └── Reviewer → reviews final diff
  │
  ↓
Parent integrates + verifies


Sub-agents should edit the repository directly when appropriate. They should not return complete source files to the parent.


---

## Important

Delegation must never reduce correctness.

The primary agent remains responsible for:

- architectural consistency
- deterministic behavior
- integration correctness
- final verification
- compliance with project rules

Use sub-agents to reduce parent context, not to avoid responsibility.

