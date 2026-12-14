# Admission And Output Budget

Read this file when starting a managed task or when a small request expands during execution.

## Admission Check

Create a checkpoint before the next material edit when any of these is true:

- The task has two or more material phases, such as design, implementation, browser verification, deployment, or documentation.
- The task modifies several related files and then requires runtime or visual acceptance.
- The task creates or replaces a large HTML, CSS, JavaScript, document, data, or generated-code artifact.
- The task resumes interrupted work or would be costly to reconstruct from the workspace alone.

Do not infer that an already long conversation makes every next request managed. Judge the requested work and re-evaluate only when its scope changes.

## Output Budget Guard

Context-window compaction and per-turn output capacity are different limits. A turn can stop after a large patch or many tool calls even while the active context remains well below its compaction threshold.

Repeated tool round trips add another pressure source: each model step can carry the same large active history again. A thread can therefore exhaust the current turn's processing budget without reaching the model window or automatic compaction threshold. Do not interpret a below-threshold active context as proof that another long browser, test, or remote-verification loop is safe.

An optional Token guard can emit a bounded advisory after 100 completed tool calls in one session and a phase-handoff signal after 250. These are cumulative replay guards, not proof of exact billing. At the handoff signal, finish only the current atomic operation, update and validate the checkpoint, and do not start a new system or acceptance surface in the same thread.

For large generation work:

1. Initialize the checkpoint before editing.
2. Split generated content into bounded, reviewable edits instead of one monolithic tool call when practical.
3. After the files land, record the paths and remaining acceptance work before starting browser, remote, hardware, or other tool-heavy verification.
4. Checkpoint again after each verification surface. Keep raw screenshots and logs in their owning project or a temporary workspace.
5. Preserve enough response capacity to report the result. If the turn is already tool-heavy, persist the next action before another expensive step.

Do not keep lowering project-level automatic compaction merely because a tool-heavy turn stopped below the current threshold. Change one threshold at a time, apply it only to new or restarted runtimes, and preserve a documented rollback value. If the same acceptance contract compacts twice before it closes, or if a summary loses necessary detail, treat the threshold as over-frequent: restore the rollback value and use a phase handoff. Repeated successful compaction without `turn_aborted` is evidence that recovery works; it is not evidence that an even lower threshold will finish an ever-growing thread.

The guard does not claim an exact output-token limit. Use observable phase boundaries rather than relying on an unavailable remaining-output counter.
