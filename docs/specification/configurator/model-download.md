# Model download
[Configurator](README.md) · [System specification](../README.md)

The mode `llamacpp` needs two model files on disk, in the GGUF format that llama.cpp loads. This page owns which files are downloaded, from where, and how each one is verified. Read it before you change `thorondor_cli/models.py`, `download_models_command` in `thorondor_cli/app.py` or the download on the `Mode` screen.

## Files

`LLAMACPP_EMBEDDING_MODEL` and `LLAMACPP_RERANKER_MODEL` in `.env.llamacpp` name the files as container paths. A path `/models/<name>` means the file `<project>/models/<name>`, which Compose mounts read-only.

| File | Source |
|---|---|
| `bge-m3.gguf` | `bge-m3-Q8_0.gguf` of `gpustack/bge-m3-GGUF` on Hugging Face |
| `bge-reranker-v2-m3.gguf` | `bge-reranker-v2-m3-Q8_0.gguf` of `gpustack/bge-reranker-v2-m3-GGUF` on Hugging Face |

`LLAMACPP_MODEL_SOURCES` pins each source to one commit of its repository, and `LLAMACPP_MODEL_SHA256` holds the expected checksum. Change both together. Licenses and sizes are in [Deployment](../deployment/README.md).

## Flow

`thorondor download-models`, the button `Download models` and the button `llamacpp (GGUF)` run `ensure_llamacpp_models`. For each of the two files:

1. A file that exists and is not empty stays as it is. When its checksum is known and differs, the run fails.
2. A missing file is written to `<name>.part` while its checksum is computed, with progress reports.
3. When the checksum matches, `<name>.part` is renamed to `<name>`. When it differs or the transfer fails, `<name>.part` is deleted and the run fails.

- **Command**: prints the source, the license and the target of each missing file, then the progress. It works in every mode and leaves the mode unchanged. It exits `0` when all files are present, `1` when a download fails and `2` for an unknown argument.
- **`Download models`**: the same on the `Mode` screen, without a change of mode. During the download only `Cancel download` and `Cancel` stay enabled.
- **`llamacpp (GGUF)`**: downloads and then saves the mode.

## Limits

- The two buttons start a run only when a file is missing. With both files present they verify no checksum; the command always does.
- A name without an entry in `LLAMACPP_MODEL_SOURCES` cannot be downloaded: the run fails and asks for the file to be placed under `models/` by hand. Such a file is accepted without a checksum.
- Files are looked up only directly under `models/`. A path with a subfolder is skipped.
- Each run downloads the files one after the other and starts a failed file from the beginning.
- `Cancel download` cancels the worker of the screen. The download loop does not check for that.

## Decision

- [Model files are pinned by revision and checksum and never overwritten](../../adr/0708-pin-model-files-and-never-overwrite-them.md)
- [Choosing llama.cpp downloads the missing models](../../adr/0709-choosing-llamacpp-downloads-the-missing-models.md)
