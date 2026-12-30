# Contributing

How to set up a development copy, check a change and propose it. Everyone who takes part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Set up

You need Python 3.13, and Docker with Compose for the checks that read the Compose files.

- On Windows, follow [prerequisites](docs/agents/verify.md#prerequisites-and-environment-setupteardown) in the verification playbook.
- On Linux, create and activate a virtual environment, then install the locks that the workflows use:

  ```bash
  python3.13 -m venv .venv
  source .venv/bin/activate
  python -m pip install -r orchestrator/requirements-dev.lock
  python -m pip install -e ".[dev]"
  ```

Set `THORONDOR_HOME` to a new temporary folder before you run the tests, so that they do not touch a `~/.thorondor` you use.

## Make a change

1. Find the capability that owns the files you want to change in the [implementation map](docs/specification/implementation.md), and read its page.
2. Read the row for your kind of change in [Engineering](docs/specification/engineering/README.md#your-change). It names the rules to follow and says when the change is done.
3. Keep the change small and limited to its purpose, and prove a change of behavior with a test ([conventions](docs/specification/engineering/README.md#conventions)).
4. Update the documents that the [review triggers](docs/DOCUMENTATION_GOVERNANCE.md#review-triggers) name for it.

Do not add source, text or tests of another project, or model files. A new component needs its license checked first and an entry in the [third-party notices](THIRD-PARTY-NOTICES.md).

## Check it

Run the [Gate 1 commands](docs/agents/verify.md#gate-1-deterministic-checks-reference) from the root of the repository. [Quality checks](docs/specification/engineering/quality-checks.md) explains what each one verifies.

## Propose it

Use the [issue forms](https://github.com/FeanorsCodeSL/thorondor/issues/new/choose) to report bugs or suggest features. The [pull request template](.github/PULL_REQUEST_TEMPLATE.md) lists what reviewers need.

Fork the repository, start a branch from `main` in your fork and open a pull request against `main`. The owner reviews and merges every change. The pull request says what changes for a person who uses Thorondor, which commands you ran, and whether the change affects a license, a model or a deployment. [Commits and pull requests](docs/specification/engineering/README.md#commits-and-pull-requests) has the rules, and the one about authors applies to every commit.

Never describe a weakness that someone could exploit in an issue, a commit or a pull request. Report it as the [security policy](SECURITY.md#reporting-a-vulnerability) says.
