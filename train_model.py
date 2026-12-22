"""Build a reproducible illustrative dataset and train the demo Random Forest."""

import itertools
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset.csv"
MODEL_PATH = BASE_DIR / "model.pkl"

NUMERIC_FEATURES = ["soil_moisture", "temperature", "humidity", "rainfall"]
CATEGORICAL_FEATURES = ["crop_type", "soil_type"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
CROP_THRESHOLDS = {
    "wheat": 28,
    "rice": 40,
    "maize": 32,
    "tomato": 35,
    "cotton": 26,
    "soybean": 30,
}
SOIL_ADJUSTMENTS = {"loamy": 0, "sandy": 3, "clay": -1}


def create_dataset():
    """Create a balanced grid labelled by a documented illustrative agronomy heuristic."""
    records = []
    for crop, soil, moisture, temperature, humidity, rainfall in itertools.product(
        CROP_THRESHOLDS,
        SOIL_ADJUSTMENTS,
        [12, 18, 24, 30, 36, 45, 55],
        [15, 22, 29, 36],
        [30, 50, 70, 90],
        [0, 3, 10, 25],
    ):
        threshold = CROP_THRESHOLDS[crop] + SOIL_ADJUSTMENTS[soil]
        threshold += 2 if temperature >= 35 else 0
        threshold -= 1 if humidity >= 85 else 0
        threshold -= 2 if rainfall >= 10 else 0
        irrigate = (moisture < threshold and rainfall < 10) or moisture < threshold - 8
        records.append(
            {
                "soil_moisture": moisture,
                "temperature": temperature,
                "humidity": humidity,
                "rainfall": rainfall,
                "crop_type": crop,
                "soil_type": soil,
                "requires_irrigation": int(irrigate),
            }
        )
    dataset = pd.DataFrame.from_records(records).drop_duplicates().dropna()
    dataset.to_csv(DATASET_PATH, index=False)
    return dataset


def train():
    dataset = create_dataset()
    x_train, x_test, y_train, y_test = train_test_split(
        dataset[FEATURES],
        dataset["requires_irrigation"].astype(int),
        test_size=0.2,
        random_state=42,
        stratify=dataset["requires_irrigation"],
    )
    transformer = ColumnTransformer(
        [
            ("numeric", "passthrough", NUMERIC_FEATURES),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )
    pipeline = Pipeline(
        [
            ("features", transformer),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=180,
                    min_samples_leaf=2,
                    class_weight="balanced",
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    pipeline.fit(x_train, y_train)
    predictions = pipeline.predict(x_test)
    accuracy = accuracy_score(y_test, predictions)
    report = classification_report(y_test, predictions, output_dict=True, zero_division=0)
    metrics = {
        "accuracy": round(float(accuracy), 4),
        "precision": round(float(report["1"]["precision"]), 4),
        "recall": round(float(report["1"]["recall"]), 4),
        "confusion_matrix": confusion_matrix(y_test, predictions).tolist(),
    }
    joblib.dump(
        {
            "pipeline": pipeline,
            "feature_columns": FEATURES,
            "metrics": metrics,
            "model_version": "synthetic-rf-v1",
            "dataset_note": "Illustrative synthetic examples; not validated agronomic ground truth.",
        },
        MODEL_PATH,
    )
    print(f"Dataset: {len(dataset)} illustrative records saved to {DATASET_PATH}")
    print(f"Model: {MODEL_PATH}")
    print(f"Holdout accuracy: {metrics['accuracy']:.3f}")
    print(f"Holdout precision: {metrics['precision']:.3f}")
    print(f"Holdout recall: {metrics['recall']:.3f}")
    print(f"Confusion matrix [actual rows, predicted columns]: {metrics['confusion_matrix']}")
    print("Note: metrics measure recovery of the synthetic labelling heuristic, not field performance.")
    return metrics


if __name__ == "__main__":
    train()
