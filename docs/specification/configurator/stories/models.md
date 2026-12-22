# Models
[Configurator](../README.md) · [User stories](../../stories.md)

What you can do to choose where the two models of Thorondor run and to download their files. One model compares texts by meaning (embedding) and the other puts the best passages first (reranker). The behavior is described in [Model modes](../model-modes.md) and [Model download](../model-download.md).

## User Stories

### Choose where the models run

#### MDL-01 — Use the model containers of Thorondor

**Story.** As a person without a model server of my own, I want Thorondor to run both models in its containers, so that I have nothing else to set up.

- **AC1:** Given the `Mode` screen, when the mode `bundled-models` is saved, then `.env` sends both kinds of model request to the containers that Thorondor starts.
- **AC2:** Given a project without settings, when the mode `bundled-models` is saved, then `.env` names the exact version of each model.

#### MDL-02 — Run the models from files on this computer

**Story.** As a person who wants to run the models with llama.cpp, I want their files fetched when I choose it, so that one choice is enough.

- **AC1:** Given that neither model file is on this computer, when I press `llamacpp (GGUF)` on the `Mode` screen, then both files are downloaded into the `models` folder, the mode is saved, and I am back on the home screen.
- **AC2:** Given that the model files are missing, when the llama.cpp mode is saved without them, then Thorondor stops with an error and creates no `.env`, so I am not left with half of the settings.

#### MDL-03 — Move between the choices with the arrow keys

**Story.** As a person at a terminal, I want to reach every choice with the arrow keys, so that I need no mouse.

- **AC1:** Given that the `Mode` screen has just opened, when I press `Down` twice and `Up` once, then the focus goes from `BYO endpoints` to `bundled-models (TEI)`, to `llamacpp (GGUF)` and back to `bundled-models (TEI)`.

### Download the model files

#### MDL-04 — Download the files ahead of time

**Story.** As a person who plans to use llama.cpp later, I want to download the files without changing the mode, so that they are there when I need them.

- **AC1:** Given that neither file is on this computer, when I press `Download models` on the `Mode` screen, then both files are saved, no mode is written, and I stay on the screen until I press `Esc`.
- **AC2:** Given that the download server answers with an error, when I press `Download models`, then the screen tells me that the download failed, and no file is saved for that model.

#### MDL-05 — Download the files from the command line

**Story.** As a person who writes scripts, I want a command that downloads the files, so that I do not need the dashboard.

- **AC1:** Given that one of the two files is already there, when I run `thorondor download-models`, then only the other one is downloaded, and the first one stays as it was.
- **AC2:** Given a file to download, when I run `thorondor download-models`, then I read its name and its license.
- **AC3:** Given that both files are missing, when Thorondor downloads them, then it saves both and reports its progress.

#### MDL-06 — Never use a wrong or incomplete file

**Story.** As a person who runs downloaded models, I want each file compared with its known fingerprint, so that I never run a damaged or replaced one.

- **AC1:** Given a file whose content differs from its fingerprint, when Thorondor downloads it, then it reports an error and keeps neither the file nor a partial copy.
- **AC2:** Given a file on this computer whose content differs from its fingerprint, when Thorondor checks it, then it reports an error and leaves the file unchanged.
- **AC3:** Given that a download has finished, when I look into the `models` folder, then no partial copy is left.

## Test contract

No test contacts Hugging Face: the answers of the download server are simulated, with the expected checksums replaced to match. The tests with `model_mode` in their name are in `thorondor_cli/tests/test_tui_forms.py`.

| Story | Criterion | Test |
|---|---|---|
| MDL-01 | AC1 | `test_model_mode_apply_persists_bundled_models_to_env`, which opens the screen and calls its save method instead of pressing the button |
| MDL-01 | AC2 | `test_write_complete_env_allows_bundled_mode` in `thorondor_cli/tests/test_tui_state.py` |
| MDL-02 | AC1 | `test_model_mode_llamacpp_auto_downloads_then_saves` |
| MDL-02 | AC2 | `test_llamacpp_missing_gguf_does_not_write_half_valid_env` in `thorondor_cli/tests/test_tui_state.py` |
| MDL-03 | AC1 | `test_model_mode_arrow_keys_move_focus_through_buttons` |
| MDL-04 | AC1 | `test_model_mode_download_button_fetches_models_without_changing_mode` |
| MDL-04 | AC2 | `test_model_mode_download_error_is_surfaced_in_status`; `test_ensure_llamacpp_models_raises_on_http_error` in `thorondor_cli/tests/test_models.py` |
| MDL-05 | AC1, AC2 | `test_download_models_subcommand_fetches_missing_gguf` in `thorondor_cli/tests/test_app_cli.py`; `test_ensure_llamacpp_models_skips_present_files` in `thorondor_cli/tests/test_models.py` proves AC1 again |
| MDL-05 | AC3 | `test_ensure_llamacpp_models_writes_files_and_reports_progress` in `thorondor_cli/tests/test_models.py`, which calls the function behind the command |
| MDL-06 | AC1 | `test_download_model_rejects_checksum_mismatch_without_installing_file` in `thorondor_cli/tests/test_models.py` |
| MDL-06 | AC2 | `test_download_model_rejects_existing_checksum_mismatch_without_overwriting` in `thorondor_cli/tests/test_models.py` |
| MDL-06 | AC3 | `test_ensure_llamacpp_models_writes_atomically` in `thorondor_cli/tests/test_models.py` |
