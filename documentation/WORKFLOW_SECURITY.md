# Workflow Automation Security Model

DevStation enforces defense-in-depth safeguards across manual, scheduled, and event-triggered workflows:

1. **Allowlisted Action Registry:** Only registered `action_type` identifiers execute (`WorkflowActionRegistry`). Unregistered types or arbitrary module strings are rejected with HTTP `400`.
2. **No Arbitrary Code or Shell Execution:** Variable substitution permits only static `project.*`, `workflow.*`, `execution.id`, `vars.*`, and `steps.*` references. `command.run_preset` uses `subprocess.Popen(..., shell=False)` argument arrays strictly inside registered project roots and blocks `;`, `&`, `|`, `>`, `<`, `$`, and backticks.
3. **Approval Gates (`Waiting for Approval`):** Sensitive or irreversible steps (`git.commit`, `hosting.trigger_deployment`, `docker.compose` `down`, custom commands, and any step with `requires_approval: true`) pause execution and create an `AutomationApproval` tied to that exact execution step and redacted parameters. Rejecting an approval fails the execution without continuing; approvals cannot authorize other runs.
4. **Non-Retryable Side Effects:** `WorkflowValidator` forbids configuring retries (`max_retries > 0`) on non-idempotent actions (`git.commit`, `git.pull`, `docker.compose`, `hosting.trigger_deployment`, `quality.run_profile`, `notification.emit`).
5. **DPAPI Secret Vault & Output Redaction:** Sensitive workflow variables are encrypted with Windows DPAPI (`api_secrets`) and scrubbed (`[REDACTED]`) from step logs, output dicts, error summaries, and approval parameter snapshots.
6. **Concurrency, Bounds & Cancellation:** Per-workflow duplicate runs are blocked (`409`), global active runs are capped (`MAX_CONCURRENT_EXECUTIONS = 4`), step output excerpts are bounded (`32 KB`), and execution history is capped (`100` runs/workflow). Cancelling stops only DevStation-owned executions/subprocesses.
7. **Host Permission Boundary:** Commands execute as the local Windows user without OS sandboxing unless invoked inside Docker containers.
