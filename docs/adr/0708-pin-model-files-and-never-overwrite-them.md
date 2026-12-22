# Model files are pinned by revision and checksum and never overwritten

The command downloads the two model files of the llama.cpp mode from Hugging Face. Each source address names one commit of its repository, each file has an expected SHA-256 checksum in the code, and a file reaches its final name only after the checksum matches. A file that already exists is never replaced: a different checksum is reported as an error and the file stays. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Model download](../specification/configurator/model-download.md) and `thorondor_cli/models.py`.
