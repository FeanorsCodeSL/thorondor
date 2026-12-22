# llama.cpp servers are an alternative to the bundled servers

The profile `bundled-models` runs Text Embeddings Inference, whose pinned image is built for CUDA and exists only for `linux/amd64`. `docker-compose.llamacpp.yml` replaces both model services with llama.cpp servers that read local GGUF files, and leaves the core services unchanged. The reason is a local workflow on Windows that includes the models. The overlay is also the bundled choice for ARM64 hosts, which the pinned Text Embeddings Inference image does not support.

Governs [Deployment](../specification/deployment/README.md), [Model servers](../specification/deployment/model-servers.md), [Compose stacks](../specification/deployment/compose-stacks.md), [Deploy scripts](../specification/deployment/deploy-scripts.md), `docker-compose.llamacpp.yml`, `.env.llamacpp.example`, `scripts/deploy-llamacpp.ps1` and `scripts/deploy-llamacpp.sh`.
