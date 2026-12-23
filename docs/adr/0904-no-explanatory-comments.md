# Code carries no explanatory comments

Python, shell, PowerShell, Compose and configuration files carry no comment that explains the code, and explanations are written only in Markdown files. The reason is that the code is then the only artifact that describes the implementation. Docstrings and tool directives such as `# noqa` and `# type: ignore` are present in the code; the explanatory comments in a few scripts and YAML files are exceptions that new code does not follow.

Governs [Engineering](../specification/engineering/README.md), `orchestrator`, `thorondor_cli` and `scripts`.
