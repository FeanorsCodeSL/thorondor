# The mode is read from the endpoints

A project is in one of three modes, and the mode selects the Compose profile and the extra files of a deployment. No key of `.env` stores it: the command compares `EMBEDDING_ENDPOINT` and `RERANKER_ENDPOINT` with the addresses of the two sets of model containers, and any other combination is the mode for a person's own servers. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Model modes](../specification/configurator/model-modes.md) and `thorondor_cli/state.py`.
