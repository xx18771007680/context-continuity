---
name: context-continuity
description: Maintain resumable checkpoints for substantial Codex work. Use for multi-phase builds or reworks, implementation followed by browser/test/deployment verification, large generated artifacts or tool output, and explicit continuity/recovery requests; do not use for short questions or genuinely small single-file edits.
---

# Context Continuity

Externalize the small amount of state needed to finish a long task without replaying the conversation.

## Activation

Use this workflow when at least one condition is true:

- The user explicitly requests continuity, checkpointing, or recovery.
- The work has at least two material phases or independently verifiable systems.
- Implementation is followed by browser, test, deployment, hardware, or remote verification.
- A rebuild or generation step will create large files, large tool arguments, or large tool output.
- Tool-heavy verification or likely interruption makes recovery material.

Do not create checkpoint files for ordinary questions, short diagnoses, or small single-file edits.

Re-evaluate after scope changes. If a small request turns into a rebuild or multi-phase implementation, initialize a checkpoint before the next material edit.

## Start Or Continue

For a new managed task, read [checkpoint-schema.md](references/checkpoint-schema.md) and [admission-and-output-budget.md](references/admission-and-output-budget.md), then initialize it with `scripts/context_checkpoint.py` before the first material edit. Pass the user's original task title through `--title`; it remains immutable across phase changes and recovery. Use a generated opaque task id; never place customer, candidate, contract, or credential data in the id.

For an existing task after compaction, interruption, or a new chat, read [recovery.md](references/recovery.md). Validate the checkpoint before trusting it. For repeated verification loops, native compaction, or material scope growth, also read [phase-handoff.md](references/phase-handoff.md).

## Working Rules

1. Treat one checkpoint as one accepted objective and acceptance contract. If the user adds a materially different deliverable or verification surface, preserve the current boundary and start a new checkpoint/session for the new contract.
2. Work one verifiable phase at a time. Update the checkpoint after a phase, immediately after a large generation step, before and after expensive verification, on a blocker, and before handoff.
3. Record conclusions, paths, error signatures, and verification results. Leave large logs and raw source material in their owning project; do not paste them into checkpoints.
3a. When authorized agents share a managed task, record each assignment with `scripts/context_checkpoint.py team` at delegation and material handoff. Before recovery, checkpoint the last reported status, next action, and concise evidence for every active assignment. On resume, follow [recovery.md](references/recovery.md) to reconcile and reassign unfinished work under current delegation authority; a saved status does not restart an agent.
4. Treat checkpoint claims as leads until the current workspace diff and cited verification confirm them.
5. Split large file creation or replacement into bounded edits. Native compaction protects the active context, not a single turn's output allowance; do not spend the rest of a tool-heavy turn on uncheckpointed verification.
6. Treat repeated model/tool round trips over a large active history as a separate risk. Each round can carry the same history again, so persist the phase before high-fanout verification even when the active context is below the window or compaction threshold.
   An optional Token guard may use a 100-call advisory for an acceptance-contract check and a 250-call signal for a validated checkpoint and phase handoff after the current atomic operation.
7. Treat the first native compaction in a managed task as an advisory continuity check. Continue the current accepted phase when the summary preserves the objective, pending work, and decisive evidence. Hand off only when the same acceptance contract compacts a second time, required detail is missing, or another circuit breaker in [references/phase-handoff.md](references/phase-handoff.md) applies. After checkpoint validation, give the user that reference's compact directed-resume block only if the task remains active or blocked with a concrete next action. Never emit a `/clear` handoff for a completed task, and never claim that ordinary natural language can execute the Codex `/clear` UI command.
8. After two failed implement-verify loops on the same hypothesis, checkpoint and hand off even if native compaction has not occurred. Raw logs belong in the owning project or a temporary workspace; carry only decisive evidence forward.
9. Rely on Codex native compaction for context-window pressure. This skill does not enlarge the model window or directly execute UI slash commands. The user must enter `/clear`; after the new chat starts, the directed-resume message is the reliable recovery request. Keep `继续上一个任务` only as a compatibility fallback when a single relevant active bundle is unambiguous.
10. Finish the task normally. Mark it completed only when its pending work and blockers are empty, then archive the checkpoint.
11. Treat hardware, firmware, persistent service, remote deployment, and UI/browser acceptance as separate system boundaries. Crossing one starts a new acceptance contract even if the user says only "continue".

## Safety

- Never store full transcripts, private reasoning, secrets, credentials, raw personal data, or raw sensitive business documents.
- Do not change Codex configuration, invoke remote systems, or broaden permissions merely because this skill is active.
- Keep runtime checkpoints out of Git and long-term memory stores.
- If checkpoint validation fails, stop automatic recovery and preserve the files for review.
