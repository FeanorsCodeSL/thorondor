# Model files are pinned by revision and checksum and never overwritten

The command downloads the two model files of the llama.cpp mode from Hugging Face. The revision and the SHA-256 checksum of each file are pinned in the code, for the reason that [Third-party images and models are pinned](0800-pinned-images-and-models.md) gives, and a file reaches its final name only after the checksum matches. A file that already exists is never replaced: a different checksum is reported as an error and the file stays. The reason for never replacing a file was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Model download](../specification/configurator/model-download.md) and `thorondor_cli/models.py`.
