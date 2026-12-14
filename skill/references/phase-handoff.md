# Phase Handoff

Read this file when a managed task reaches native compaction, repeats the same implement-verify loop, or gains a materially different acceptance target.

## Circuit Breakers

Hand off before starting more material work when any condition is true:

- The same acceptance contract has produced a second native compaction, or a compaction summary has lost detail required to continue safely.
- The same hypothesis or change has failed two bounded verification loops.
- The user adds a new deliverable, device, deployment target, or acceptance surface that can be completed independently.
- The work crosses a system boundary such as hardware diagnosis to firmware development, firmware to a persistent local service, local service to remote deployment, or backend delivery to a new UI/browser acceptance surface. Treat each boundary as a new acceptance contract even when the user says only "continue".
- Raw browser, hardware, remote, or diagnostic output is becoming the main working context.
- The session reaches the configured cumulative round-trip advisory or handoff signal. A context below the native compaction threshold is not permission to keep replaying it hundreds of times.

## Safe Boundary

1. Finish only the operation already in flight. If it affects hardware, deployment, or an external process, bring it to a safe observable state before stopping.
2. Run at most the cheapest decisive check for that operation. Do not begin another broad test matrix or new fix attempt.
3. Store raw logs and captures in their owning project or a temporary workspace. Record only the conclusion, exact path, error signature, and verification result in the checkpoint.
4. Update the completed item, pending work, blockers, and one concrete next action. Validate the bundle.
5. Only after validation succeeds, and only when the task remains `active` or `blocked` with a concrete next action, use the checkpoint's immutable `original_title` as the first line, then replace all placeholders below with the values returned by `validate`. Never derive or overwrite this line from the current phase or `next_action`. Legacy bundles without `original_title` use their original objective's first line. Never emit a `/clear` handoff when the validated task is completed, pending work and blockers are empty, or no next action remains. Keep the copy block to four lines and the whole block within 320 characters:

   ```text
   <原始任务标题>
   继续指定任务：<任务ID>
   恢复：<恢复包绝对路径>
   先校验该任务；通过后按恢复包“下一动作”继续，忽略其他任务；失败则报告错误并停止。
   ```

   Precede the block only with `恢复包已验证。输入 /clear 后粘贴：`. Never leave placeholders in the delivered text. Do not present the handoff as ready before validation, and do not imply that natural language can execute `/clear`.
6. In the focused new chat/session, treat `继续指定任务：<任务ID>` as an explicit directed recovery request. Validate that exact task again, read its named recovery package first, and ignore unrelated active bundles. Keep `继续上一个任务` only as a compatibility fallback when one relevant bundle is unambiguous.

An atomic operation is one edit, command, transfer, flash, or verification already underway. It is not an entire remaining phase. The handoff rule protects continuity; it does not authorize abandoning an unsafe external operation or marking incomplete work complete.
