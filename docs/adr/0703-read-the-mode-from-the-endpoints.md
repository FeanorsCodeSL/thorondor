# The mode is read from the endpoints

A project is in one of two modes (`llamacpp` or `byo`), and the mode selects the Compose profile and the extra files of a deployment. No key of `.env` stores it: the command detects `llamacpp` when `.env.llamacpp` exists and `EMBEDDING_ENDPOINT` is `http://embedding:8080`, and treats any other combination as `byo` for a person's own servers. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Model modes](../specification/configurator/model-modes.md) and `thorondor_cli/state.py`.
