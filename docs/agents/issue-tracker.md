# Issue tracker

Where work on this repository is tracked, where plans live and where proof is posted. The workflow skills read this page before they create, claim or close work. The board and the tracker helper are private to the `FeanorsCodeSL` organization.

## Tracker

GitHub Project `#2` ("Fëanor's Code") of the `FeanorsCodeSL` organization, Pattern A:

- **Epics** are issues in `FeanorsCodeSL/company` and link the active specification in this repository.
- **Executable Sub-Issues and repository bugs** are issues in `FeanorsCodeSL/thorondor`, linked as native GitHub Sub-Issues of their Epic, with native `blockedBy` links where order matters.
- **Product field**: `Thorondor` on every Epic, Sub-Issue and bug of this repository.
- **Status columns**: `Inbox` (untriaged or under investigation), `Next` (approved, ready to claim), `Doing` (claimed), `Waiting on someone` (blocked on input, or a Draft pull request awaiting human merge), `Done` (merged and closed).

This repository is public, so its issues, branches and plans are public. A security weakness is never described in an issue, a committed file or a pull request here: it goes to a private channel ([SECURITY.md](../../SECURITY.md#reporting-a-vulnerability)) or to the private Epic.

### Board helper

`$FEANORS_DEV_ENVIRONMENT_ROOT/scripts/lib/github_board.py` wraps `gh` with the `feanorscode` account and refuses any repository outside `FeanorsCodeSL`. When the variable is unset, the helper is in the sibling checkout `../feanors-dev-environment`. Never run `gh auth switch`.

| Operation | Arguments after `python "$FEANORS_DEV_ENVIRONMENT_ROOT/scripts/lib/github_board.py"` |
|---|---|
| Validate the workspace | `check-target` |
| Read the board | `board-status --product Thorondor` |
| Create or link an Epic | `create-epic --title "<title>" --body-file <path> --product Thorondor --status Inbox` (or `--issue <num\|url>`) |
| Create a Sub-Issue or bug | `create-sub-issue --repo FeanorsCodeSL/thorondor --parent <epic-num\|url> --blocked-by <nums\|urls> --title "<title>" --body-file <path> --product Thorondor --status Next` |
| Link a parent or a blocker | `link-issues --repo FeanorsCodeSL/thorondor --issue <num\|url> --parent <epic-num\|url> --blocked-by <nums\|urls>` |
| Compute the unblocked frontier | `frontier --parent <epic-num\|url> --product Thorondor` |
| Claim a ticket | `claim --repo FeanorsCodeSL/thorondor --issue <num\|url> --worktree <path> --session <id>` |
| Move a ticket | `set-status --repo FeanorsCodeSL/thorondor --issue <num\|url> --status "Waiting on someone"` |
| Post a Proof Bundle | `post-proof --target-type <issue\|pr> --repo FeanorsCodeSL/thorondor --target <num\|url> --proof-json <path>` |

`claim` moves an issue to `Doing` only when it is open and neither `Doing` nor `Done`.

## Plans

An active effort keeps its working documents under `plans/<slug>/`:

- `investigation.md`: exploration, alternatives, evidence and open decisions.
- `research/`: the cited notes `investigation.md` links.
- `spec.md`: the agreed destination, the user stories, the Story Verification Matrix and the tickets.

`execute` deletes `plans/<slug>/` in the closing commit, after the documentation holds everything that stays true.

## Proof Bundles and pull requests

- Pull requests target `dev`, the branch that collects the work of every plan, and open as Drafts. A new branch starts from `dev`.
- The Glass-Box Proof Bundle is posted on each delivered ticket and on the pull request.
- A delivery pull request carries `Closes #<ticket>` for every delivered issue and `Closes FeanorsCodeSL/company#<epic>` when it completes the Epic. GitHub acts on these lines only when a pull request merges into the default branch, `main`: after a merge into `dev`, close the delivered issues and move them to `Done` by hand.
- Merging or closing a pull request, pushing to `main` or `dev` and deleting a remote branch need an explicit instruction from the repository owner for that action.
