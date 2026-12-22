class AlertAgent:
    LOW_MOISTURE_THRESHOLD = 20

    def create_alerts(self, field: dict, recommendation: dict) -> dict:
        alerts = []
        if field["soil_moisture"] < self.LOW_MOISTURE_THRESHOLD:
            alerts.append(
                {
                    "level": "warning",
                    "code": "low_soil_moisture",
                    "message": (
                        f"Low soil moisture: {field['soil_moisture']:.1f}% is below "
                        f"the {self.LOW_MOISTURE_THRESHOLD}% review threshold."
                    ),
                }
            )
        if recommendation["priority"] == "High":
            alerts.append(
                {
                    "level": "critical",
                    "code": "high_irrigation_priority",
                    "message": "High irrigation priority: review field conditions promptly before irrigating.",
                }
            )
        if not alerts:
            alerts.append(
                {
                    "level": "info",
                    "code": "no_critical_alerts",
                    "message": "No low-moisture or high-priority alert was detected for these inputs.",
                }
            )
        return {
            "agent": "Alert Agent",
            "status": "completed",
            "alerts": alerts,
            "alert_count": sum(alert["level"] in {"warning", "critical"} for alert in alerts),
        }
