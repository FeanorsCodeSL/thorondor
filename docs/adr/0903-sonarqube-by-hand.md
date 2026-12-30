# SonarQube analysis runs by hand

A person runs `scripts/sonar.ps1` from a developer machine for the coverage suite and the SonarQube scan. No workflow does. A scan on each push to `dev` was rejected: it depended on one machine of the organization being online, so runs waited in the queue and changes looked unfinished after every required check had passed. `scripts/docs/check_knowledge_base.py` is left out of the analysis: it is a byte-identical copy whose original belongs to another repository, so a remark on it cannot be resolved here.

Governs [Engineering](../specification/engineering/README.md), [Quality checks](../specification/engineering/quality-checks.md), `scripts/sonar.ps1` and `sonar-project.properties`.
