# Deployment
[System specification](../README.md)

How the Thorondor stack is configured, started, checked and released. Read this page before you change a Compose file, an image, an environment variable, a deploy or smoke script, or a release. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the Compose stacks, the images, the environment variables, the secrets, the deploy and smoke scripts, and the release workflow.

## How it behaves

`docker-compose.yml` is the base stack, `docker-compose.llamacpp.yml` adds model servers that read local files from `models/`, and `docker-compose.production.yml` runs published images and joins the external network that `THORONDOR_APP_NETWORK` names.

## Where to change it

The services are in the `docker-compose*.yml` files, the variables are in the `.env*.example` files, and `orchestrator/settings.py` reads the orchestrator's variables.

## Source and verification

The [implementation map](../implementation.md) lists the source files, `orchestrator/tests/test_settings.py` tests the settings, and the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) render each Compose stack.

## Outcomes to preserve

`load_settings` raises `RuntimeError` with the name of a required variable that is missing, which `test_missing_required_var_raises` in `orchestrator/tests/test_settings.py` proves.

## Surface

The entry points are the scripts `deploy`, `deploy-llamacpp` and `smoke` in `scripts/`, each in a PowerShell and a Bash version, and the GitHub Actions workflow `publish-images`.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
