# MCP conformance
[Agent interface](README.md) · [System specification](../README.md)

This page owns the test of `/mcp` against the public MCP conformance suite: what it claims, how to run it, and how a run is judged. The profile is `tools/mcp-conformance/profile.json`, and `orchestrator/mcp_conformance_profile.py` validates it and scores the results. The scenarios belong to the [conformance project](https://github.com/modelcontextprotocol/conformance/tree/a9896553900a2ef61787b57adfcbbe936a8ab1f9), at the commit that the profile pins.

## Claim

A clean run supports one statement: `2026-07-28 selected tool-server profile evidence`. It covers the four tools and the stateless transport. It says nothing about prompts, resources, completion, tasks, sampling, elicitation or authorization.

| Class | Scenarios | How they count |
|---|---|---|
| Direct gate | `tools-list`, `server-sse-multiple-streams`, `dns-rebinding-protection` | Every check counts |
| Mixed | `server-stateless`, `caching` | Each check has its own disposition in the profile: gate or informational |
| Fixture-dependent | 32 scenarios | Run and recorded, never counted: they need the tools, prompts and resources of a reference server |
| Not scored | 13 scenarios | Listed in the profile; the runner refuses to run them |

The first three classes are the 37 required scenarios.

## Run it

1. Install Node `24.19.0`, the version in `tools/mcp-conformance/.nvmrc`.
2. Install the pinned runner, [`@modelcontextprotocol/conformance`](https://www.npmjs.com/package/@modelcontextprotocol/conformance/v/0.2.0-alpha.10) `0.2.0-alpha.10`: `npm ci --prefix tools/mcp-conformance --ignore-scripts`.
3. Run the profile into an empty folder: `python scripts/run-mcp-conformance.py --output-dir <folder>`.
4. Read `evaluation.json` in that folder. The exit code is `0` when the run is clean.

`run-mcp-conformance.py` starts `scripts/mcp-conformance-server.py`, the real application with faked dependencies, on a free loopback port. It needs no container and sends no request to the web.

| Option | Default | Meaning |
|---|---|---|
| `--output-dir` | Required | An empty or new folder |
| `--scenario` | All 37 | One required scenario; can be repeated |
| `--readiness-timeout` | `20` | Seconds to wait for the server |
| `--runner-timeout` | `60` | Seconds per scenario |

The folder receives `server.log`, one `runner-<scenario>.log` and one `server-<scenario>-<time>/checks.json` per scenario, `manifest.json` and `evaluation.json`.

`python scripts/evaluate-mcp-conformance.py <folder> --manifest <folder>/manifest.json` scores an existing run again. `--allow-missing` accepts absent scenarios, and `--scenario` narrows the expected set.

The CI job `mcp-conformance` in `.github/workflows/release-guard.yml` runs the full profile and uploads the folder.

## How a run is judged

A run is `clean` when all of these hold:

- every expected scenario has a result;
- at least one gate check passed, and none failed;
- every gate requirement of the profile has its minimum of passed checks; a missing one counts as a failure;
- no informational check has a warning without a rationale in the profile;
- no check of a mixed scenario is missing from the profile.

A gate check with a warning does not fail the run. The two checks for list-change notifications have a rationale, because the server sends none.

The manifest is refused, and the run is not clean, when its claim or protocol version differs from the profile, a scenario timed out, the runner returned something else than `0` or `1`, a direct gate returned another code than `0`, or a result folder is repeated or belongs to another scenario.

## Change the pinned runner

Change these together; `load_profile` fails when they differ:

1. `tools/mcp-conformance/package.json`, `package-lock.json` and `.nvmrc`.
2. `runner` in `tools/mcp-conformance/profile.json`.
3. `_validate_runner` in `orchestrator/mcp_conformance_profile.py`. A change of the suite's commit also changes `_validate_profile_metadata`.
4. The pins in `test_profile_has_frozen_scenario_sets_and_runner_pins` in `orchestrator/tests/test_mcp_conformance_profile.py`.
5. The `actions/setup-node` commit in `.github/workflows/release-guard.yml`, when that action changes.

## Limits

- A run with `--scenario` writes the same claim. Read `expected_scenarios` in `evaluation.json` for what it covered.
- `scripts/mcp-conformance-server.py` is only for tests. It adds `GET /__conformance__/state` and `POST /__conformance__/release`, and with `--block-fetch` it holds the first fetch until it is released.

## Decision

- [The conformance claim covers only the tool server](../../adr/0625-the-conformance-claim-covers-only-the-tool-server.md)
- [A conformance run is judged from its own manifest](../../adr/0626-a-conformance-run-is-judged-from-its-own-manifest.md)
- [An unknown conformance check fails the run](../../adr/0627-an-unknown-conformance-check-fails-the-run.md)
- [The conformance tools are pinned exactly and twice](../../adr/0628-the-conformance-tools-are-pinned-exactly-and-twice.md)
