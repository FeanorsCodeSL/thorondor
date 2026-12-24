# Choosing llama.cpp downloads the missing models

The llama.cpp containers cannot start without two model files on disk. When a person chooses that mode and a file is missing, the `Mode` screen downloads it and then saves the mode. No environment file is written before both files are present, so that a project is never left with half of the settings. The plan of the dashboard had the screen show guidance instead of downloading. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Model modes](../specification/configurator/model-modes.md), [Model download](../specification/configurator/model-download.md) and `thorondor_cli/tui/screens/model_mode.py`.
