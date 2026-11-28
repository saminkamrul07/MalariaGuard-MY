# Model files

The portfolio ZIP includes `malariaguard.keras` and its matching `manifest.json` in this folder. These files are excluded from Git by default. The app loads this pair from `models/`, verifies the checksum and class order, and accepts the trained Keras model in safe mode. The model uses one 224 × 224 RGB cell crop and outputs a scalar parasitized-class score.

After training, copy both files from the same run into this directory. Use the corresponding outputs from that run if updating the performance page. Load only Keras files you trust. The NIH data and source image examples are acquired locally. See the [dataset card](../docs/DATASET_CARD.md) and [model card](../docs/MODEL_CARD.md).
