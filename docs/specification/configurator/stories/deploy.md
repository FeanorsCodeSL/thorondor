# Deploy
[Configurator](../README.md) · [User stories](../../stories.md)

What Thorondor does when you deploy it from the dashboard: it starts everything in Docker and then checks that a search works. The behavior is described in [Deployment from the dashboard](../stack-deployment.md). [Dashboard](dashboard.md) holds the story that opens the `Validate` and `Deploy` screens.

## User Stories

### Start the stack

#### DEP-01 — Start everything in one go

**Story.** As a person who has finished the settings, I want one deployment to do every step in the right order, so that I do not have to know the Docker commands.

- **AC1:** Given a project with settings, when a deployment runs and every step succeeds, then Docker Compose first checks the configuration, then builds, and then starts the stack in the background.

#### DEP-02 — Start with my own model servers

**Story.** As a person who runs model servers on this computer, I want the deployment to use the additional Compose file that connects them, so that I do not have to name it myself.

- **AC1:** Given model servers at `localhost`, when Thorondor puts the Docker Compose command together, then it uses `.env`, `docker-compose.yml` and `docker-compose.host-endpoints.yml`, and selects no model profile.

### Know that it works

#### DEP-03 — Wait until Thorondor is ready

**Story.** As a person who deploys Thorondor, I want the deployment to wait until the service answers, so that I do not use it too early.

- **AC1:** Given a service that answers that its status is `ok`, when the deployment waits for it, then the deployment goes on.
- **AC2:** Given a service that keeps answering with another status, when the waiting time is over, then the deployment fails.

#### DEP-04 — See a real search succeed

**Story.** As a person who deploys Thorondor, I want it to try a search at the end, so that I know that all its parts work together.

- **AC1:** Given a search that returns passages, says that they were ranked and stays within the size limit, when the deployment checks the answer, then it accepts it.
- **AC2:** Given a search that returns no passage, when the deployment checks the answer, then the deployment fails.

## Test contract

Every test is in `thorondor_cli/tests/test_deploy.py` and calls the functions of `thorondor_cli/deploy.py`. Docker, the service and the search are simulated. No test presses `Start deploy` or reads the log of the screen.

| Story | Criterion | Test |
|---|---|---|
| DEP-01 | AC1 | `test_deploy_runs_config_build_up_sequence` |
| DEP-02 | AC1 | `test_compose_args_include_env_files_profiles_and_overlays`, `test_compose_args_omit_host_overlay_for_remote_byo` and `test_deploy_fails_when_required_host_overlay_is_missing` |
| DEP-03 | AC1, AC2 | `test_wait_for_health_requires_ok_status` |
| DEP-04 | AC1, AC2 | `test_smoke_search_asserts_response_shape` |
