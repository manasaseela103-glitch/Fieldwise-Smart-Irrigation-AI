class RecommendationAgent:
    STAGE_ROOT_DEPTH_M = {"seedling": 0.15, "vegetative": 0.30, "flowering": 0.40, "maturity": 0.25}
    TARGET_MOISTURE = {"rice": 42, "tomato": 36, "maize": 34, "wheat": 30, "soybean": 32, "cotton": 28}

    def recommend(self, field: dict, prediction: dict) -> dict:
        required = prediction["requires_irrigation"]
        deficit = max(0, self.TARGET_MOISTURE[field["crop_type"]] - field["soil_moisture"])
        area_sq_m = field["field_area"] * 4046.856
        efficiency = 0.75
        water_litres = (
            area_sq_m * self.STAGE_ROOT_DEPTH_M[field["growth_stage"]] * (deficit / 100) * 1000 / efficiency
        )
        if not required:
            water_litres = 0

        heat_loss = max(0, field["temperature"] - 20) * 0.035
        dry_air_loss = max(0, 60 - field["humidity"]) * 0.004
        rain_gain = min(field["rainfall"], 20) * 0.18
        irrigation_gain = 6 if required else 0
        predicted_moisture = max(
            0,
            min(100, field["soil_moisture"] - 0.7 - heat_loss - dry_air_loss + rain_gain + irrigation_gain),
        )
        priority = "Low"
        if required:
            priority = "High" if deficit >= 15 or field["soil_moisture"] < 15 else "Medium"
        recommended_time = (
            "Tomorrow, 05:30–08:00" if field["temperature"] >= 32 else "Tomorrow, 06:00–09:00"
        ) if required else "No irrigation today; reassess in 24 hours"

        if required:
            explanation = (
                f"The trained Random Forest recommends irrigation for {field['crop_type']} in "
                f"{field['soil_type']} soil. Moisture is {field['soil_moisture']:.1f}%; "
                f"recent rainfall is {field['rainfall']:.1f} mm. "
                "Water quantity is an illustrative root-zone estimate, not a calibrated field prescription."
            )
        else:
            explanation = (
                f"The trained Random Forest does not recommend irrigation for this input. "
                f"Moisture is {field['soil_moisture']:.1f}% with {field['rainfall']:.1f} mm rainfall; "
                "recheck the field and sensor reading tomorrow."
            )
        return {
            "agent": "Recommendation Agent",
            "status": "completed",
            "predicted_moisture": round(predicted_moisture, 1),
            "water_litres": round(water_litres, 0),
            "recommended_time": recommended_time,
            "priority": priority,
            "explanation": explanation,
            "estimate_note": "Water quantity and projected moisture are illustrative estimates.",
        }
