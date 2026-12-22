# Triage labels

The five triage classifications and the label that marks each one on `FeanorsCodeSL/thorondor`. `triage` reads this page before it labels an issue.

| Classification | GitHub label | Project `#2` status | Next step |
|---|---|---|---|
| `bug` | `bug` | `Next` | Bug Lane: `bug`, `execute`, `harden` |
| `design` | `design` | `Next` | Design Lane: `investigate`, `spec`, `execute` |
| `free` | `free` | `Next` | Free Lane: a small, reversible change executed directly |
| `needs-info` | `needs-info` | `Waiting on someone` | The reporter answers the questions in the issue |
| `wontfix` | `wontfix` | Unchanged; a comment gives the reason | None; closing the issue needs the owner's instruction |

When an issue first needs a label of this table that the repository lacks, create it with `gh label create <name> -R FeanorsCodeSL/thorondor`. The labels `documentation`, `duplicate`, `enhancement`, `good first issue`, `help wanted`, `invalid` and `question` are GitHub defaults and carry no workflow meaning.
