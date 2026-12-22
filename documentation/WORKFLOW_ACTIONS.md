# Supported Workflow Action Types

Every workflow step executes through an allowlisted action registered in `agent/src/automation/registry.py`, delegating directly to existing DevStation Phase 1–11 services.

| Category | Action Type | Underlying Service | Sensitive / Approval | Retryable |
|---|---|---|---|---|
| Environment | `env.check_tools` | `environment_service.scan()` | No | Yes |
| Commands | `command.run_preset` | `process_manager.run_quality_command()` (`npm_test`, `npm_lint`, `npm_build`, `pytest`, `python_version`, `node_version`, or tool-allowlisted custom cmd) | Custom commands: **Yes** | Yes (presets) |
| Git | `git.status` | `git_service.get_repository_status()` | No | Yes |
| Git | `git.fetch` | `git_service.fetch_repository()` | No | Yes |
| Git | `git.pull` | `git_service.pull_repository()` | No | No |
| Git | `git.commit` | `git_service.create_commit()` | **Yes (Always)** | No |
| API Workbench | `api.execute_saved` | `api_request_service.execute_saved_request_by_id()` | No | Yes |
| Docker | `docker.status` | `docker_environment_service.get_status()` | No | Yes |
| Docker | `docker.container_inspect` | `docker_container_service.inspect_container()` & `get_logs()` | No | Yes |
| Docker | `docker.compose` | `docker_compose_service.inspect_compose_project()` / `run_compose_operation()` (`inspect`, `up`, `stop`, `restart`, `down`) | `down`: **Yes** | No |
| Quality | `quality.run_tests` | `test_runner_service.start_test_run()` | No | Yes |
| Quality | `quality.run_lint` | `lint_service.run_lint()` | No | Yes |
| Quality | `quality.run_typecheck` | `type_check_service.run_type_check()` | No | Yes |
| Quality | `quality.run_coverage` | `coverage_service.run_project_coverage()` | No | Yes |
| Quality | `quality.run_profile` | `quality_profile_service.run_profile()` | No | No |
| Hosting | `hosting.deployment_status` | `deployment_service.list_deployments()` | No | Yes |
| Hosting | `hosting.trigger_deployment` | `deployment_service.trigger_deployment(..., confirm_deploy=True)` | **Yes (Always)** | No |
| Notifications | `notification.emit` | `Activity` SQLite table + `/ws/v1/events` broadcast | No | No |

## Safe Variable Placeholders
- Project context: `{{project.id}}`, `{{project.name}}`, `{{project.path}}`
- Workflow / run metadata: `{{workflow.id}}`, `{{workflow.name}}`, `{{execution.id}}`
- Workflow variables: `{{vars.<key>}}`
- Previous step outputs: `{{steps.<step_slug>.status}}`, `{{steps.<step_slug>.exit_code}}`, `{{steps.<step_slug>.stdout}}`, `{{steps.<step_slug>.stderr}}`

Arbitrary code, `eval`, Python/JS expressions, and unrestricted host environment variables are blocked by `validate_variable_references()`.
