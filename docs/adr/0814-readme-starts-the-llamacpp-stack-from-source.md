# The README starts the llama.cpp stack built from source

A person who follows `README.md` needs one route that works from the first step to a search. The route clones the repository, builds the first-party images and runs the llama.cpp model servers on the processor, in the order of the verification playbook. The one-line install is not offered there while the images that it selects do not serve `/health`, because its deployment waits for that route and fails.

Governs [Deployment](../specification/deployment/README.md), [Deploy scripts](../specification/deployment/deploy-scripts.md), [README.md](../../README.md#start-it), [the full stack check](../agents/verify.md#full-stack), `scripts/deploy-llamacpp.ps1` and `scripts/deploy-llamacpp.sh`.
