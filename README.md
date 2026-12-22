# Smart Irrigation Decision Support System

A Flask, SQLite, and Random Forest demonstration for exploring irrigation decisions. It includes farmer accounts, crop and field measurements, private prediction history, a responsive dashboard, soil-moisture projections, and a seven-day weather view.

> **Important:** The bundled training data is synthetic and its labels follow an illustrative rule. It is not agronomist-validated ground truth. Accuracy, precision, and recall describe agreement with that rule on a held-out synthetic test set; they are not evidence of field accuracy. Use calibrated sensors and local agronomic advice before making real irrigation decisions. Soil-moisture projections and water quantities are estimates, not measured forecasts.

## Features

- Password-hashed registration, login, logout, and farmer-specific prediction history.
- Server-validated crop, soil, area, growth-stage, and weather measurements.
- Reproducible sample CSV generation, Random Forest training, holdout metrics, and Joblib model export.
- A four-agent workflow: Data Analysis validates and summarizes submitted field data; Prediction calls the existing trained Random Forest; Recommendation calculates illustrative water, timing, priority, and explanation; Alert flags low moisture and high-priority recommendations. The coordinator runs the agents sequentially and surfaces failed steps.
- The dashboard and recommendation view display five individual status cards (coordinator plus four agents), each with its analysis and output. Physically valid inputs outside the synthetic model's training ranges are accepted with an explicit reliability warning; invalid or missing values are rejected with a field-specific message.
- The complete combined workflow result is stored with each SQLite prediction and is available on the recommendation page and in the expandable details in **Prediction history**. Existing databases are migrated automatically to add the workflow-results column.
- **Crop health & pest advisory** is available from the dashboard sidebar. Select a crop, observed symptoms, and symptom severity to see possible symptom matches, a clearly scoped review-risk level, prevention practices, non-chemical next steps, and an agricultural-expert pesticide warning. Advisory history is private to the farmer and stored separately from irrigation predictions.
- Crop-root-zone water estimate (field area is entered in acres), an illustrative next-day moisture estimate, priority, and suggested irrigation time.
- Seven-day soil-moisture projection based on the latest saved measurement. Forecast values after today are marked simulated.
- Seven-day simulated weather by default. To request a live Open-Meteo forecast, configure both `OPEN_METEO_LATITUDE` and `OPEN_METEO_LONGITUDE`; no API key is required. If the live request fails, the dashboard warns and labels the fallback simulated data.
- SQLite persistence and responsive Bootstrap dashboard with Chart.js plots.

## Run locally in VS Code

1. Open this project folder in VS Code.
2. Create and activate a virtual environment in the VS Code terminal:

   ```powershell
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use `.venv\Scripts\python.exe` instead of activating.
3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Generate `dataset.csv` and train `model.pkl`:

   ```powershell
   python train_model.py
   ```

5. Start the website:

   ```powershell
   python app.py
   ```

6. Open http://127.0.0.1:5000, register a farmer account, and add a field from **New analysis**.

The SQLite database is initialized automatically as `database.db`. If `SECRET_KEY` is unset, the app generates an ephemeral secret at startup; sessions are invalidated when the app restarts. Set a private, persistent `SECRET_KEY` environment variable before deployment. `FLASK_DEBUG=1` enables Flask's development debugger and should only be used on a local machine. Bootstrap and Chart.js are loaded from their public CDNs.

### Optional live weather

In PowerShell, set the coordinates for an Open-Meteo forecast:

```powershell
$env:OPEN_METEO_LATITUDE = "12.97"
$env:OPEN_METEO_LONGITUDE = "77.59"
python app.py
```

Coordinates must be decimal latitude and longitude. With neither variable set, the dashboard clearly shows simulated demonstration data. With one missing or a failed request, it displays a warning and labels the displayed fallback as simulated.

## Example input and output

Example input: tomato, loamy soil, 1 acre, 18% measured moisture, 34°C, 45% humidity, 0 mm recent rainfall, vegetative stage. With the generated dataset and model, this input returns **irrigation recommended (high priority)**, an illustrative **22.8%** next-day moisture estimate, approximately **291,374 L** for the entered field area, and a suggested time of **tomorrow, 05:30–08:00**. The yes/no decision comes from the fitted Random Forest. This training run reported **99.19% accuracy, 98.72% precision, and 99.43% recall**, with confusion matrix `[[906, 9], [4, 694]]` (actual rows, predicted columns). These values measure agreement with the synthetic labelling heuristic, not field performance. Re-training or changing the dataset may change these outputs.

## Files

```text
app.py                  Flask routes, validation, SQLite, forecasts
train_model.py          Reproducible synthetic data and model training
agents/                 Data Analysis, Prediction, Recommendation,
                        Alert, and workflow coordinator modules
dataset.csv             Generated by `python train_model.py`
model.pkl               Generated by `python train_model.py`
database.db             Created automatically by Flask
templates/              Landing, authentication, dashboard, and analysis pages
static/css/style.css    Responsive green-and-white design
static/js/script.js     Interactive Chart.js visualizations and form checks
static/images/          Optional local images (the demo uses a CSS illustration)
```

Training metrics are printed by `train_model.py`. The confusion matrix is in actual-row, predicted-column order. `dataset.csv`, `model.pkl`, and `database.db` are generated artifacts; regenerate the dataset and model with the training script. SQLite database contents contain account and farm data, so do not publish a populated local database.

## Demo checklist

- Register, sign out, then log back in.
- Submit a crop form and review its result.
- Confirm each agent's output and farmer alerts on the recommendation page.
- Open **History**, expand the agent workflow details, and verify the combined result was saved.
- Open **Crop health & pests**, submit a crop symptom advisory, and verify it appears in the advisory history without changing irrigation prediction history.
- Open the dashboard to see the current field, weather source label, alerts, and charts.
- Try boundary values (for example 101% moisture) to verify server-side validation.
- Run `python -m unittest discover -s tests -v` to exercise registration, login, prediction, history, and validation.

This is a college-project demonstration, not a production irrigation controller. It does not control pumps or replace field sensors, local weather services, or expert advice.
