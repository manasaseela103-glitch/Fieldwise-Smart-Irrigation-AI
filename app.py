import json
import os
import re
import secrets
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

import joblib
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from crop_health import (
    CROPS as HEALTH_CROPS,
    SEVERITIES as HEALTH_SEVERITIES,
    SYMPTOMS,
    SYMPTOM_CROPS,
    assess_crop_health,
)
from agents import (
    AgentCoordinator,
    AgentWorkflowError,
    AlertAgent,
    DataAnalysisAgent,
    PredictionAgent,
    RecommendationAgent,
)


BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "database.db"
MODEL_PATH = BASE_DIR / "model.pkl"


def parse_agent_workflow(serialized):
    stored = json.loads(serialized or "{}")
    if isinstance(stored, list):
        return {"agent_results": stored}
    if not isinstance(stored, dict):
        raise ValueError("Saved agent workflow data must be a JSON object or list.")
    return stored


def build_agent_status_cards(workflow, latest=None):
    by_name = {
        item["agent"]: item
        for item in workflow.get("agent_results", [])
        if isinstance(item, dict) and "agent" in item
    }
    workflow_complete = workflow.get("workflow_status") == "completed"
    waiting_status = "Not recorded" if latest else "Waiting"

    def step_status(name):
        item = by_name.get(name)
        if item:
            return item.get("status", "unknown").capitalize()
        return waiting_status

    data_result = by_name.get("Data Analysis Agent", {})
    prediction_result = by_name.get("Prediction Agent", {})
    recommendation_result = by_name.get("Recommendation Agent", {})
    alert_result = by_name.get("Alert Agent", {})
    alerts = alert_result.get("alerts", [])
    output = (
        f"{'Irrigation recommended' if workflow.get('requires_irrigation') else 'No irrigation recommended'} · "
        f"{workflow.get('priority', '—')} priority · "
        f"{workflow.get('water_litres', 0):,.0f} L estimated"
        if workflow_complete
        else "Submit a field analysis to run and coordinate the four specialist agents."
        if not latest
        else "No agent workflow was saved with this older prediction."
    )
    return [
        {
            "name": "Agent Coordinator",
            "status": "Completed" if workflow_complete else waiting_status,
            "analysis": "Runs Data Analysis → Prediction → Recommendation → Alert in order.",
            "output": output,
            "details": [
                f"Specialist agents completed: {sum(item.get('status') == 'completed' for item in by_name.values())}/4",
                f"Final irrigation decision: {'Required' if workflow.get('requires_irrigation') else 'Not required'}"
                if workflow_complete
                else "Final decision: not available",
            ],
            "warnings": [],
            "alerts": [],
        },
        {
            "name": "Data Analysis Agent",
            "status": step_status("Data Analysis Agent"),
            "analysis": "Validates crop, soil, growth stage, field area, and weather measurements.",
            "output": data_result.get("summary", "No field analysis is available yet."),
            "details": [
                f"Input flags: {'; '.join(data_result.get('flags', [])) or 'None'}",
                f"Missing values: {', '.join(data_result.get('missing_values', [])) or 'None'}",
            ],
            "warnings": data_result.get("warnings", []),
            "alerts": [],
        },
        {
            "name": "Prediction Agent",
            "status": step_status("Prediction Agent"),
            "analysis": prediction_result.get("basis", "Evaluates the validated field data."),
            "output": prediction_result.get("decision", "No model prediction is available yet."),
            "details": [
                f"Model version: {prediction_result.get('model_version', workflow.get('model_version', '—'))}",
                "Training data: synthetic demonstration examples",
            ],
            "warnings": [],
            "alerts": [],
        },
        {
            "name": "Recommendation Agent",
            "status": step_status("Recommendation Agent"),
            "analysis": recommendation_result.get("explanation", "Uses the model output and field details."),
            "output": (
                f"{recommendation_result.get('water_litres', workflow.get('water_litres', 0)):,.0f} L estimated · "
                f"{recommendation_result.get('recommended_time', workflow.get('recommended_time', 'Timing unavailable'))} · "
                f"{recommendation_result.get('priority', workflow.get('priority', '—'))} priority"
                if recommendation_result or workflow_complete
                else "Water requirement and timing will appear after analysis."
            ),
            "details": [recommendation_result.get("estimate_note", "Water and moisture values are estimates.")],
            "warnings": [],
            "alerts": [],
        },
        {
            "name": "Alert Agent",
            "status": step_status("Alert Agent"),
            "analysis": "Checks for low soil moisture and high irrigation priority.",
            "output": (
                "; ".join(alert.get("message", "") for alert in alerts)
                if alerts
                else "Alerts will appear after analysis."
                if not latest
                else "No alert details were saved with this prediction."
            ),
            "details": [],
            "warnings": [],
            "alerts": alerts,
        },
    ]


def prepare_crop_health_history(rows):
    history = []
    for row in rows:
        item = dict(row)
        item["symptoms_text"] = ", ".join(
            symptom["label"] for symptom in json.loads(item.pop("symptoms_json"))
        )
        history.append(item)
    return history


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DATABASE=str(DATABASE),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    @app.before_request
    def protect_posts():
        if request.method == "POST":
            submitted = request.form.get("csrf_token", "")
            expected = session.get("_csrf_token", "")
            if not submitted or not expected or not secrets.compare_digest(submitted, expected):
                abort(400, description="Your form session expired. Refresh the page and try again.")

    @app.context_processor
    def inject_template_values():
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_urlsafe(32)
        return {"csrf_token": session["_csrf_token"], "current_year": date.today().year}

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    coordinator = AgentCoordinator(
        DataAnalysisAgent(),
        PredictionAgent(),
        RecommendationAgent(),
        AlertAgent(),
    )

    def init_db():
        db = sqlite3.connect(app.config["DATABASE"])
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS farmers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS crop_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_id INTEGER NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
                    crop_type TEXT NOT NULL,
                    soil_type TEXT NOT NULL,
                    field_area REAL NOT NULL,
                    soil_moisture REAL NOT NULL,
                    temperature REAL NOT NULL,
                    humidity REAL NOT NULL,
                    rainfall REAL NOT NULL,
                    growth_stage TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    crop_record_id INTEGER NOT NULL REFERENCES crop_records(id) ON DELETE CASCADE,
                    requires_irrigation INTEGER NOT NULL,
                    predicted_moisture REAL NOT NULL,
                    water_litres REAL NOT NULL,
                    recommended_time TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    explanation TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS crop_health_advisories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_id INTEGER NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
                    crop_type TEXT NOT NULL,
                    symptoms_json TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    possible_identifications_json TEXT NOT NULL,
                    recommendations_json TEXT NOT NULL,
                    pesticide_advisory TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_crop_records_farmer
                    ON crop_records(farmer_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_crop_health_advisories_farmer
                    ON crop_health_advisories(farmer_id, created_at DESC);
                """
            )
            prediction_columns = {
                row[1] for row in db.execute("PRAGMA table_info(predictions)").fetchall()
            }
            if "agent_results" not in prediction_columns:
                db.execute(
                    "ALTER TABLE predictions ADD COLUMN agent_results TEXT NOT NULL DEFAULT '[]'"
                )
            db.commit()
        finally:
            db.close()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "farmer_id" not in session:
                flash("Please log in to access your farm dashboard.", "info")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def load_model():
        if not MODEL_PATH.exists():
            raise RuntimeError("The trained model is missing. Run `python train_model.py` first.")
        return joblib.load(MODEL_PATH)

    @app.route("/")
    def index():
        if "farmer_id" in session:
            return redirect(url_for("dashboard"))
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not name or len(name) > 80:
                flash("Enter your name (up to 80 characters).", "danger")
            elif len(email) > 254 or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is None:
                flash("Enter a valid email address.", "danger")
            elif len(password) < 8 or len(password) > 128:
                flash("Use a password between 8 and 128 characters.", "danger")
            else:
                try:
                    cursor = get_db().execute(
                        "INSERT INTO farmers (name, email, password_hash) VALUES (?, ?, ?)",
                        (name, email, generate_password_hash(password)),
                    )
                    get_db().commit()
                except sqlite3.IntegrityError:
                    flash("An account with that email already exists. Please log in.", "warning")
                else:
                    session.clear()
                    session["farmer_id"] = cursor.lastrowid
                    session["farmer_name"] = name
                    flash("Your account is ready. Add a field to get your first recommendation.", "success")
                    return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            farmer = get_db().execute("SELECT * FROM farmers WHERE email = ?", (email,)).fetchone()
            password = request.form.get("password", "")
            if farmer is None or len(password) > 128 or not check_password_hash(farmer["password_hash"], password):
                flash("Email or password is incorrect.", "danger")
            else:
                session.clear()
                session["farmer_id"] = farmer["id"]
                session["farmer_name"] = farmer["name"]
                return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        db = get_db()
        farmer_id = session["farmer_id"]
        rows = db.execute(
            """SELECT c.*, p.id AS prediction_id, p.requires_irrigation, p.predicted_moisture,
                      p.water_litres, p.recommended_time, p.priority, p.explanation,
                      p.agent_results, p.model_version
               FROM crop_records c JOIN predictions p ON p.crop_record_id = c.id
               WHERE c.farmer_id = ? ORDER BY c.created_at DESC, c.id DESC LIMIT 10""",
            (farmer_id,),
        ).fetchall()
        latest = dict(rows[0]) if rows else None
        workflow = parse_agent_workflow(latest["agent_results"]) if latest else {}
        agent_cards = build_agent_status_cards(workflow, latest)
        if latest:
            latest["agent_results"] = workflow.get("agent_results", [])
        forecast = build_soil_forecast(latest) if latest else []
        weather, weather_error = get_weather_forecast()
        recent_history = rows[:5]
        stats = db.execute(
            """SELECT COUNT(*) AS predictions,
                      COALESCE(SUM(p.water_litres), 0) AS water,
                      COALESCE(SUM(p.requires_irrigation), 0) AS irrigation_count
               FROM predictions p JOIN crop_records c ON p.crop_record_id = c.id
               WHERE c.farmer_id = ?""",
            (farmer_id,),
        ).fetchone()
        return render_template(
            "dashboard.html",
            latest=latest,
            forecast=forecast,
            weather=weather,
            weather_error=weather_error,
            history=recent_history,
            stats=stats,
            agent_cards=agent_cards,
        )

    @app.route("/crop-details", methods=["GET", "POST"])
    @login_required
    def crop_details():
        if request.method == "POST":
            try:
                combined_result = coordinator.run(request.form, load_model)
            except AgentWorkflowError as error:
                flash(str(error), "danger")
                return render_template(
                    "crop_details.html",
                    form=request.form,
                    agent_results=error.agent_results,
                ), error.status_code
            values = next(
                result["validated_inputs"]
                for result in combined_result["agent_results"]
                if result["agent"] == "Data Analysis Agent"
            )
            db = get_db()
            cursor = db.execute(
                """INSERT INTO crop_records
                   (farmer_id, crop_type, soil_type, field_area, soil_moisture, temperature,
                    humidity, rainfall, growth_stage)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session["farmer_id"], values["crop_type"], values["soil_type"], values["field_area"],
                    values["soil_moisture"], values["temperature"], values["humidity"],
                    values["rainfall"], values["growth_stage"],
                ),
            )
            crop_id = cursor.lastrowid
            db.execute(
                """INSERT INTO predictions
                   (crop_record_id, requires_irrigation, predicted_moisture, water_litres,
                    recommended_time, priority, explanation, model_version, agent_results)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    crop_id,
                    int(combined_result["requires_irrigation"]),
                    combined_result["predicted_moisture"],
                    combined_result["water_litres"],
                    combined_result["recommended_time"],
                    combined_result["priority"],
                    combined_result["explanation"],
                    combined_result["model_version"],
                    json.dumps(combined_result, ensure_ascii=False),
                ),
            )
            prediction_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            db.commit()
            return redirect(url_for("prediction", prediction_id=prediction_id))
        return render_template("crop_details.html", form={})

    @app.route("/prediction/<int:prediction_id>")
    @login_required
    def prediction(prediction_id):
        result = get_db().execute(
            """SELECT p.*, c.crop_type, c.soil_type, c.field_area, c.soil_moisture,
                      c.temperature, c.humidity, c.rainfall, c.growth_stage, c.created_at
               FROM predictions p JOIN crop_records c ON c.id = p.crop_record_id
               WHERE p.id = ? AND c.farmer_id = ?""",
            (prediction_id, session["farmer_id"]),
        ).fetchone()
        if result is None:
            abort(404)
        combined_result = parse_agent_workflow(result["agent_results"])
        return render_template(
            "prediction.html",
            result=result,
            agent_results=combined_result.get("agent_results", []),
            alerts=combined_result.get("alerts", []),
            workflow_summary=build_agent_status_cards(combined_result, dict(result))[0],
            workflow_status=combined_result.get("workflow_status", "not_recorded"),
        )

    @app.route("/history")
    @login_required
    def history():
        rows = get_db().execute(
            """SELECT p.*, c.crop_type, c.soil_type, c.field_area, c.soil_moisture,
                      c.growth_stage, c.created_at
               FROM predictions p JOIN crop_records c ON c.id = p.crop_record_id
               WHERE c.farmer_id = ? ORDER BY c.created_at DESC, p.id DESC""",
            (session["farmer_id"],),
        ).fetchall()
        history_items = []
        for row in rows:
            item = dict(row)
            combined_result = parse_agent_workflow(item["agent_results"])
            item["agent_results"] = combined_result.get("agent_results", [])
            item["alerts"] = combined_result.get("alerts", [])
            history_items.append(item)
        return render_template("history.html", history=history_items)

    @app.route("/crop-health", methods=["GET", "POST"])
    @login_required
    def crop_health():
        db = get_db()
        if request.method == "POST":
            crop_type = request.form.get("crop_type", "")
            symptoms = request.form.getlist("symptoms")
            severity = request.form.get("severity", "")
            try:
                advisory = assess_crop_health(crop_type, symptoms, severity)
            except ValueError as error:
                flash(str(error), "danger")
                entries = db.execute(
                    """SELECT id, crop_type, symptoms_json, severity, risk_level, created_at
                       FROM crop_health_advisories WHERE farmer_id = ?
                       ORDER BY created_at DESC, id DESC LIMIT 20""",
                    (session["farmer_id"],),
                ).fetchall()
                return render_template(
                    "crop_health.html",
                    crops=HEALTH_CROPS,
                    symptoms=SYMPTOMS,
                    symptom_crops=SYMPTOM_CROPS,
                    severities=HEALTH_SEVERITIES,
                    form=request.form,
                    selected_symptoms=symptoms,
                    advisory_history=prepare_crop_health_history(entries),
                ), 400
            cursor = db.execute(
                """INSERT INTO crop_health_advisories
                   (farmer_id, crop_type, symptoms_json, severity, risk_level,
                    possible_identifications_json, recommendations_json, pesticide_advisory)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session["farmer_id"],
                    advisory["crop_type"],
                    json.dumps(advisory["symptoms"], ensure_ascii=False),
                    advisory["severity"],
                    advisory["risk_level"],
                    json.dumps(advisory["possible_identifications"], ensure_ascii=False),
                    json.dumps(
                        {
                            "risk_basis": advisory["risk_basis"],
                            "prevention_suggestions": advisory["prevention_suggestions"],
                            "non_chemical_treatments": advisory["non_chemical_treatments"],
                            "disclaimer": advisory["disclaimer"],
                        },
                        ensure_ascii=False,
                    ),
                    advisory["pesticide_advisory"],
                ),
            )
            db.commit()
            return redirect(url_for("crop_health_detail", advisory_id=cursor.lastrowid))

        entries = db.execute(
            """SELECT id, crop_type, symptoms_json, severity, risk_level, created_at
               FROM crop_health_advisories WHERE farmer_id = ?
               ORDER BY created_at DESC, id DESC LIMIT 20""",
            (session["farmer_id"],),
        ).fetchall()
        return render_template(
            "crop_health.html",
            crops=HEALTH_CROPS,
            symptoms=SYMPTOMS,
            symptom_crops=SYMPTOM_CROPS,
            severities=HEALTH_SEVERITIES,
            form={},
            selected_symptoms=[],
            advisory_history=prepare_crop_health_history(entries),
        )

    @app.route("/crop-health/<int:advisory_id>")
    @login_required
    def crop_health_detail(advisory_id):
        row = get_db().execute(
            """SELECT * FROM crop_health_advisories
               WHERE id = ? AND farmer_id = ?""",
            (advisory_id, session["farmer_id"]),
        ).fetchone()
        if row is None:
            abort(404)
        advisory = dict(row)
        advisory["symptoms"] = json.loads(advisory.pop("symptoms_json"))
        advisory["possible_identifications"] = json.loads(
            advisory.pop("possible_identifications_json")
        )
        recommendations = json.loads(advisory.pop("recommendations_json"))
        advisory.update(recommendations)
        return render_template("crop_health_result.html", advisory=advisory)

    init_db()
    return app


def build_soil_forecast(latest):
    start = date.today()
    moisture = float(latest["soil_moisture"])
    temp = float(latest["temperature"])
    humidity = float(latest["humidity"])
    rain = float(latest["rainfall"])
    required = bool(latest["requires_irrigation"])
    values = [{"label": "Latest", "moisture": round(moisture, 1), "actual": True}]
    for offset in range(1, 8):
        day = start + timedelta(days=offset)
        day_temp = max(12, min(42, temp + ((offset % 3) - 1) * 2.5))
        day_humidity = max(25, min(95, humidity + ((offset % 4) - 2) * 4))
        simulated_rain = max(0, (rain * 0.35 - offset * 0.4)) if offset % 3 == 0 else 0
        daily_loss = 0.45 + max(0, day_temp - 20) * 0.04 + max(0, 60 - day_humidity) * 0.008
        moisture = max(0, min(100, moisture - daily_loss + simulated_rain * 0.2))
        if offset == 1 and required:
            moisture = min(100, moisture + 4)
        values.append(
            {
                "label": day.strftime("%a"),
                "date": day.isoformat(),
                "moisture": round(moisture, 1),
                "actual": False,
                "simulated": True,
            }
        )
    return values


def get_weather_forecast():
    latitude = os.environ.get("OPEN_METEO_LATITUDE")
    longitude = os.environ.get("OPEN_METEO_LONGITUDE")
    if latitude is None and longitude is None:
        return simulated_weather(), None
    if latitude is None or longitude is None:
        return simulated_weather(), "Set both OPEN_METEO_LATITUDE and OPEN_METEO_LONGITUDE to enable live weather."
    try:
        lat, lon = float(latitude), float(longitude)
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError("Coordinates are out of range.")
        query = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code",
                "hourly": "relative_humidity_2m",
                "daily": "temperature_2m_max,precipitation_sum,weather_code",
                "forecast_days": 7,
                "timezone": "auto",
            }
        )
        req = urllib.request.Request(
            f"https://api.open-meteo.com/v1/forecast?{query}",
            headers={"User-Agent": "SmartIrrigationDemo/1.0"},
        )
        import json

        with urllib.request.urlopen(req, timeout=6) as response:
            payload = json.loads(response.read().decode("utf-8"))
        current = payload["current"]
        daily = payload["daily"]
        days = []
        for index, forecast_date in enumerate(daily["time"][:7]):
            day_prefix = forecast_date
            humidity_values = [
                value for timestamp, value in zip(
                    payload.get("hourly", {}).get("time", []),
                    payload.get("hourly", {}).get("relative_humidity_2m", []),
                ) if timestamp.startswith(day_prefix) and value is not None
            ]
            days.append(
                {
                    "date": forecast_date,
                    "label": datetime.fromisoformat(forecast_date).strftime("%a"),
                    "temperature": daily["temperature_2m_max"][index],
                    "humidity": round(sum(humidity_values) / len(humidity_values)) if humidity_values else None,
                    "rainfall": daily["precipitation_sum"][index],
                    "condition": weather_condition(daily["weather_code"][index]),
                }
            )
        return {
            "source": "Live Open-Meteo forecast",
            "current": {
                "temperature": current.get("temperature_2m"),
                "humidity": current.get("relative_humidity_2m"),
                "rainfall": current.get("precipitation"),
                "condition": weather_condition(current.get("weather_code")),
            },
            "days": days,
        }, None
    except (ValueError, KeyError, TypeError, urllib.error.URLError, TimeoutError) as error:
        return simulated_weather(), f"Live weather could not be loaded ({error}). Showing clearly labelled simulated data."


def weather_condition(code):
    if code is None:
        return "Conditions unavailable"
    code = int(code)
    if code == 0:
        return "Clear"
    if code in {1, 2, 3}:
        return "Partly cloudy"
    if code in {45, 48}:
        return "Fog"
    if code in {51, 53, 55, 56, 57}:
        return "Drizzle"
    if code in {61, 63, 65, 66, 67, 80, 81, 82}:
        return "Rain"
    if code in {71, 73, 75, 77, 85, 86}:
        return "Snow"
    if code in {95, 96, 99}:
        return "Thunderstorm"
    return "Variable"


def simulated_weather():
    today = date.today()
    days = []
    for offset in range(7):
        day = today + timedelta(days=offset)
        days.append(
            {
                "date": day.isoformat(),
                "label": "Today" if offset == 0 else day.strftime("%a"),
                "temperature": round(25 + (offset % 4) * 1.7, 1),
                "humidity": 55 + (offset % 3) * 7,
                "rainfall": round(0.0 if offset % 3 else 1.2 + offset * 0.3, 1),
                "condition": ["Partly cloudy", "Clear", "Clear", "Light rain"][offset % 4],
            }
        )
    return {
        "source": "Simulated demonstration weather — no weather API configured",
        "current": {"temperature": 28, "humidity": 62, "rainfall": 0, "condition": "Partly cloudy"},
        "days": days,
    }


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
