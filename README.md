# MalariaGuard MY

**An AI-Assisted Malaria Detection, Epidemiological Surveillance and Prevention System for Malaysia**

MalariaGuard MY is an undergraduate biomedical sciences research portfolio project. It connects a cell-image classification benchmark to Malaysian malaria surveillance, exposure education and bite prevention. The public health modules address zoonotic malaria, including *Plasmodium knowlesi*. The image benchmark uses a separate Bangladesh *P. falciparum* dataset. Clinical diagnosis requires professional assessment and appropriate testing.

## What you can explore

- **AI Detection** validates batches of up to six images, screens technical quality, and runs the bundled MobileNetV2 on user-confirmed single-cell crops. An experimental occlusion view shows changes in the model score from masking image tiles. Select **Thin-film field** to screen a full microscope view without cropping. The separate field model marks candidate regions for expert review. [Field model and validation](docs/THIN_SMEAR_FIELD.md)
- **Exposure Assessment** walks through ten questions in English or Bahasa Melayu and shows emergency guidance immediately when serious warning signs are selected.
- **Prevention Centre** gives actions, rationales and primary sources for general or questionnaire-matched guidance.
- **Epidemiological Dashboard** checks official MOH bulletins for the latest notification windows and also shows annual and state counts, interactive 2D and 3D state views, human and zoonotic categories, and historical species and *P. knowlesi* views.
- **Research Reports** exports a session specimen as PDF, JSON or CSV and provides a separate calculator for independently supplied microscopy counts.
- **Scientific Resources** covers lifecycle, morphology, film types and knowlesi ecology with linked references.
- **Research and Methodology** includes the study design, actual benchmark metrics, curves, a confusion matrix, error examples and limitations.

![MalariaGuard MY overview](assets/screenshots/overview.jpg)

![Malaysian state map](assets/screenshots/surveillance.jpg)

## Run on Windows

Install 64-bit Python 3.12 with the Windows launcher enabled. Extract the ZIP, open the `MalariaGuard-MY` folder, then double-click `launch_windows.bat`. It creates a local environment, installs the pinned packages and opens Streamlit. The first launch needs internet access for the Python packages. [Python downloads](https://www.python.org/downloads/)

Alternatively, open PowerShell in the project folder and run the same steps manually.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```

Open the local address printed by Streamlit, usually `http://localhost:8501`. Press **Ctrl+C** in the terminal to stop the app. On Linux or macOS, create the environment with `python3.12 -m venv .venv` and use `.venv/bin/python` in place of the Windows path.

The full thin-smear branch and its GitHub ZIP include both models and the single-cell manifest. Other checkouts need the matching pair under `models/` for inference. The application can read bundled surveillance data and run local inference offline after dependencies have been installed. An internet connection lets the dashboard check MOH for newer bulletins.

## Architecture

```mermaid
flowchart LR
    Input[Microscopy images] --> Image[Pillow validation and technical quality checks]
    Image --> Route[User-declared specimen type]
    Route --> ML[Keras MobileNetV2 for single cells]
    Route --> Report[Session-only research reports]
    ML --> Report
    Answers[Exposure questionnaire] --> Rules[Python exposure rules]
    Rules --> Guidance[Source-linked prevention]
    Sources[DOSM, MOH and published studies] --> Data[Versioned CSV and GeoJSON]
    Data --> Dashboard[Plotly surveillance views]
    Bench[Training and held-out evaluation] --> Research[Methods, metrics and figures]
    Report --> UI[Streamlit]
    Guidance --> UI
    Dashboard --> UI
    Research --> UI
```

Stack: Python 3.12, Streamlit, TensorFlow, Keras, MobileNetV2, Pillow, Pandas, NumPy, scikit-learn, Plotly, Matplotlib and pytest.

## Acquire, train and evaluate

Run commands from the repository root. Below, `python` means the Python interpreter in your configured virtual environment.

```text
python -m training.dataset --data-dir data/raw/nih
python -m training.train_model --data-dir data/raw/nih --output models/runs/full --threads 2
python -m training.evaluate_model --data-dir data/raw/nih --run models/runs/full --output results/reproduced --threads 2
```

The first command downloads the official NIH archive (about 353 MB) and the two patient mapping files. Allow roughly 1 GB for the archive and extracted images. Each training run requires a new output directory. Use `--max-cells-per-patient-class 24` for a quicker CPU trial. This cap applies to training and validation and leaves the held-out test split intact. The released evaluation uses the full data. Training may take substantially longer on a laptop.

If training locally is inconvenient, upload [the Colab notebook](notebooks/model_training.ipynb) to Google Colab and follow its cells. It runs the same scripts on CPU or an available GPU and exports the model bundle and evaluation files. [Open Colab](https://colab.research.google.com/)

To install a newly trained model, copy `malariaguard.keras` and `manifest.json` from the same run into `models/`. To publish the corresponding new performance page, copy `figures/` and `metrics/evaluation.json` from its evaluation directory into `results/`. Also copy that run's `history.json` into `results/metrics/` and its `manifest.json` as `results/metrics/run_manifest.json`. Keep the test predictions and cell montage private. See [model files](models/README.md) and [dataset provenance](docs/DATASET_CARD.md).

## Measured benchmark

The trained model reached **93.7% accuracy**, **91.9% sensitivity** and **0.982 ROC-AUC** on 4,962 held-out cells from 30 patients. At the 0.50 threshold, it produced 235 false negatives and 76 false positives.

The evaluation used a fixed threshold of 0.50 and separated train, validation and test by patient. These are per-cell performance estimates from one source institution. The score is not clinically calibrated. False negatives occur, and a cell predicted uninfected cannot rule out patient malaria. External clinical and species validation are future work. Details and plots are in the [evaluation report](docs/EVALUATION.md).

## Tests and publication

```text
python -m pytest -q
```

Install the model bundle and run the dataset acquisition step to exercise the real-cell tests. Tests that need those files skip if the required files are absent. The test set contains authored integration examples selected after benchmark evaluation. Those examples verify the upload pipeline and class labels and are not an independent estimate of accuracy.

- [V2 release notes, source review and limitations](docs/RESEARCH_V2.md)
- [Scientific project report](docs/PROJECT_REPORT.md)
- [Methodology](docs/METHODOLOGY.md)
- [Model card](docs/MODEL_CARD.md)
- [Surveillance data sources](docs/DATA_SOURCES.md)
- [Vancouver-style references](docs/REFERENCES.md)
- [GitHub and Streamlit Cloud deployment](docs/DEPLOYMENT.md)
- [Development log](DEVELOPMENT_LOG.md)

## Future research

Prioritise external validation on appropriate Malaysian specimens and multiple microscopes, with sufficient *P. knowlesi* representation. Calibrate an externally validated patient-level system before clinical interpretation. A forecasting study could pair compatible surveillance and population data with climate, land-use and seasonal covariates, comparing forward-in-time performance with a simple temporal baseline.

## Licence

The project code uses the MIT licence. Sources provide separate terms for the microscopy data, boundary geometry, font and photography. See the [dataset card](docs/DATASET_CARD.md) and [data sources](docs/DATA_SOURCES.md).
