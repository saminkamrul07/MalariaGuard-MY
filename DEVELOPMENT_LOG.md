# Development log

## 26 November 2026

| Phase | Work completed |
| --- | --- |
| Initialisation | Created the Git repository, pinned Python 3.12 dependencies, configured Streamlit and added a Windows launcher. |
| Model development | Acquired the original NLM archive and patient mappings. Checked class counts, reconciled every PNG to its mapping and tested patient aliases. A preliminary capped CPU run exercised the pipeline. QA found that the optional collection-code suffix could consume the P marker. The parser was corrected, the split recomputed from canonical IDs and the full training and evaluation repeated. The repository reports the full run. |
| Exposure and prevention | Implemented evidence-linked rules, symptom guidance, session state and personalised actions. Verified citations against WHO, KKM, CDC and the original Sabah studies. |
| Surveillance | Transcribed DOSM and MOH notification tables and two peer-reviewed historical aggregates. Reconciled all six state-year totals to their national observation, validated the boundary codes, and documented report edition differences and missing Putrajaya data. |
| Verification | Executed `python -m pytest -q` on Linux with Python 3.12.14 and the official NIH archive and trained model present. **32 passed**. Matplotlib emitted 14 pyparsing deprecation warnings. The suite covers routing, real NIH cells of both classes, invalid inputs, absent weights, exposure rules, prevention, fever guidance and missing surveillance data. The Streamlit health endpoint returned `ok`. Shared Chrome classified real parasitized and uninfected held-out cells, rejected an invalid PNG and displayed the state map. The map uses Plotly polygon traces so browsers without WebGL can display it. |
| Delivery | Supplied source, trained model and manifest, evaluation figures and metrics, notebooks, verified data, a scientific report and publishing instructions. Used MIT for the original project code. Source data, patient mappings and diagnostic imagery retain their original terms. |

## Remaining work

- Windows, Colab and Community Cloud have reproducing instructions. This run verified the local Linux app and training pipeline. Account-backed publication is a separate step documented in the deployment guide.
- External Malaysian clinical validation, *P. knowlesi* validation, patient-level calibration, Grad-CAM and forecasting remain future research.
