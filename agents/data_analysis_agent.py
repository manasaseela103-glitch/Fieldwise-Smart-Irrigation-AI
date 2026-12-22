import math
from collections.abc import Mapping


class AgentInputError(ValueError):
    def __init__(self, message, missing_values=None):
        super().__init__(message)
        self.missing_values = missing_values or []


class DataAnalysisAgent:
    CROPS = {"wheat", "rice", "maize", "tomato", "cotton", "soybean"}
    SOILS = {"loamy", "sandy", "clay"}
    GROWTH_STAGES = {"seedling", "vegetative", "flowering", "maturity"}
    NUMERIC_RANGES = {
        "field_area": (0.01, 100000, "Field area (acres)"),
        "soil_moisture": (0, 100, "Soil moisture"),
        "temperature": (-10, 60, "Temperature"),
        "humidity": (0, 100, "Humidity"),
        "rainfall": (0, 500, "Rainfall"),
    }
    TRAINING_RANGES = {
        "soil_moisture": (12, 55),
        "temperature": (15, 36),
        "humidity": (30, 90),
        "rainfall": (0, 25),
    }

    def analyze(self, raw_values: Mapping) -> dict:
        fields = ["crop_type", "soil_type", "growth_stage", *self.NUMERIC_RANGES]
        missing = [field for field in fields if raw_values.get(field) is None or str(raw_values[field]).strip() == ""]
        if missing:
            labels = [self.NUMERIC_RANGES.get(field, (None, None, field.replace("_", " ").title()))[2] for field in missing]
            raise AgentInputError(f"Missing required values: {', '.join(labels)}.", missing)

        values = {
            "crop_type": str(raw_values["crop_type"]).strip().lower(),
            "soil_type": str(raw_values["soil_type"]).strip().lower(),
            "growth_stage": str(raw_values["growth_stage"]).strip().lower(),
        }
        if values["crop_type"] not in self.CROPS:
            raise AgentInputError("Choose a supported crop from the list.")
        if values["soil_type"] not in self.SOILS:
            raise AgentInputError("Choose a supported soil type from the list.")
        if values["growth_stage"] not in self.GROWTH_STAGES:
            raise AgentInputError("Choose a supported crop growth stage from the list.")

        for field, (minimum, maximum, label) in self.NUMERIC_RANGES.items():
            try:
                number = float(raw_values[field])
            except (TypeError, ValueError):
                raise AgentInputError(f"{label} must be a number.") from None
            if not math.isfinite(number) or not minimum <= number <= maximum:
                raise AgentInputError(f"{label} must be between {minimum:g} and {maximum:g}.")
            values[field] = number

        flags = []
        if values["soil_moisture"] < 20:
            flags.append("Low soil moisture (<20%)")
        if values["temperature"] >= 35:
            flags.append("High temperature (≥35°C)")
        if values["rainfall"] >= 10:
            flags.append("Recent rainfall may reduce irrigation demand")

        warnings = [
            (
                f"{field.replace('_', ' ').capitalize()} is outside the synthetic model training "
                f"range ({minimum:g}–{maximum:g}); this prediction may be less reliable."
            )
            for field, (minimum, maximum) in self.TRAINING_RANGES.items()
            if not minimum <= values[field] <= maximum
        ]
        area_unit = "acre" if values["field_area"] == 1 else "acres"
        summary = (
            f"{values['crop_type'].capitalize()} at {values['growth_stage']} stage in "
            f"{values['soil_type']} soil; {values['field_area']:g} {area_unit}, "
            f"{values['soil_moisture']:g}% moisture, {values['temperature']:g}°C, "
            f"{values['humidity']:g}% humidity, and {values['rainfall']:g} mm recent rainfall."
        )
        return {
            "agent": "Data Analysis Agent",
            "status": "completed",
            "summary": summary,
            "validated_inputs": values,
            "missing_values": [],
            "flags": flags,
            "warnings": warnings,
        }
