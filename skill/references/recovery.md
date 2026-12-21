# Recovery

Read this file only after compaction, interruption, a process failure, or a new chat resuming an existing managed task.

1. Run `validate --task-id <task-id>`. If hashes or schema fail, stop and preserve the task folder for review.
2. Read `恢复包.md` first. Read `证据.md` only for the specific last completed phase or current blocker.
3. Prefer the directed handoff form `继续指定任务：<任务ID>` with its absolute `恢复包.md` path. Validate only that named task, confirm the supplied path resolves to its generated recovery file, and ignore unrelated active bundles. Treat `继续上一个任务` as a compatibility fallback only; select a validated relevant bundle when unambiguous, and do not guess silently among unrelated bundles.
3a. If the recovery package lists agent assignments, treat their statuses as last reported facts. Check any live agents or threads that are actually accessible, accept completed output only after checking its evidence, and record reconciled statuses. For unfinished assignments, recreate or reassign agents only when current instructions authorize delegation and tools permit it. Pass each agent the bounded assignment, relevant checkpoint evidence, constraints, and next action. Do not assume an old agent process or thread reconnects automatically. If delegation is unavailable, continue as the parent executor and state that team restoration did not occur.
4. Inspect only task-relevant paths with scoped commands such as `git status --short -- <paths>` and `git diff -- <paths>`. In a larger dirty workspace, never dump the full repository status into context. Do not assume a recorded edit still exists.
5. Re-run the cheapest decisive verification when the prior evidence may be stale, environment-dependent, or interrupted.
6. Continue from the recorded next atomic action. After the first native compaction, continue the accepted phase when the summary preserves the objective, pending work, and decisive evidence. After a second compaction under the same acceptance contract, or when required detail is missing, complete at most the current bounded operation and its decisive check before checkpointing and handing off.
7. If the user only refined the current acceptance contract, update pending work before continuing. If the user added a materially different deliverable, system, device, or verification surface, preserve the old task boundary and initialize a separate checkpoint/session for the new contract.
8. When blocked, record the blocking condition and a concrete unblock action. Do not invent authorization or mark the task complete.

Recovery proves continuity, not correctness. Final completion still requires the task's accepted tests and evidence.
