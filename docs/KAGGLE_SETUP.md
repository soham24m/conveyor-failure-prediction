# Kaggle download setup

The Kaggle CLI is not installed in this environment and no authenticated CLI session is available. The raw gearbox dataset was not downloaded. Follow these steps on the user's machine; do not commit credentials or data.

1. Install the current CLI in the active Python environment: `python -m pip install kaggle`.
2. Sign in with the browser flow: `kaggle auth login`. If using a legacy API key instead, open <https://www.kaggle.com/settings/api>, create a legacy API key, place the downloaded file at `~/.kaggle/kaggle.json`, and run `chmod 600 ~/.kaggle/kaggle.json`.
3. Download the selected dataset to the ignored local data folder:

   ```bash
   mkdir -p data/gearbox
   kaggle datasets download -d hetarthchopra/gearbox-fault-detection-dataset-phm-2009-nasa -p data/gearbox --unzip
   ```

4. Read the dataset's `readme2.docx` and map each actual run to a condition, load (if stated), sample rate, and sensor column in `data/gearbox/metadata.csv`. Use `not stated` for fields the documentation does not report; do not infer them from run names.
5. Run `python scripts/run_gearbox_real.py --sample 12` for a small pipeline check, then run it without `--sample` for the full analysis.

The current Kaggle CLI supports browser login and API-token authentication. See [Kaggle CLI authentication](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md#authentication) and the [Kaggle dataset card](https://www.kaggle.com/datasets/hetarthchopra/gearbox-fault-detection-dataset-phm-2009-nasa).
