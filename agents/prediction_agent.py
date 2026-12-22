import pandas as pd


class PredictionAgent:
    FEATURES = ["soil_moisture", "temperature", "humidity", "rainfall", "crop_type", "soil_type"]

    def predict(self, validated_inputs: dict, model_bundle: dict) -> dict:
        row = {field: validated_inputs[field] for field in self.FEATURES}
        prediction = model_bundle["pipeline"].predict(pd.DataFrame([row], columns=self.FEATURES))[0]
        required = bool(prediction)
        return {
            "agent": "Prediction Agent",
            "status": "completed",
            "requires_irrigation": required,
            "decision": "Irrigation required" if required else "Irrigation not required",
            "model_version": model_bundle.get("model_version", "unknown"),
            "basis": "Existing trained Random Forest model",
        }
