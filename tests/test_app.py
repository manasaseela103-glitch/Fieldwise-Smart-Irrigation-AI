import os
import tempfile
import unittest

from agents import (
    AgentCoordinator,
    AgentWorkflowError,
    AlertAgent,
    DataAnalysisAgent,
    PredictionAgent,
    RecommendationAgent,
)
from app import create_app


class IrrigationAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists("model.pkl"):
            raise unittest.SkipTest("Run `python train_model.py` before the integration tests.")

    def setUp(self):
        handle, self.database = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-key",
                "DATABASE": self.database,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.unlink(self.database)

    def token(self, page):
        self.client.get(page)
        with self.client.session_transaction() as browser_session:
            return browser_session["_csrf_token"]

    def register(self, email="farmer@example.com"):
        token = self.token("/register")
        return self.client.post(
            "/register",
            data={
                "csrf_token": token,
                "name": "Demo Farmer",
                "email": email,
                "password": "securepass123",
            },
            follow_redirects=True,
        )

    def test_registration_prediction_history_and_private_results(self):
        response = self.register()
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Good day", response.data)
        for agent_name in (
            b"Agent Coordinator",
            b"Data Analysis Agent",
            b"Prediction Agent",
            b"Recommendation Agent",
            b"Alert Agent",
        ):
            self.assertIn(agent_name, response.data)
        self.assertIn(b"Simulated demo weather", response.data)
        self.assertIn(b"synthetic examples", response.data)

        token = self.token("/crop-details")
        response = self.client.post(
            "/crop-details",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "soil_type": "loamy",
                "field_area": "1",
                "soil_moisture": "18",
                "temperature": "34",
                "humidity": "45",
                "rainfall": "0",
                "growth_stage": "vegetative",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your irrigation outlook", response.data)
        self.assertIn(b"Random Forest", response.data)
        self.assertIn(b"22.8", response.data)
        self.assertIn(b"291,374", response.data)
        self.assertIn(b"High priority", response.data)
        self.assertIn(b"Agent Coordinator", response.data)
        for agent_name in (
            b"Data Analysis Agent",
            b"Prediction Agent",
            b"Recommendation Agent",
            b"Alert Agent",
        ):
            self.assertIn(agent_name, response.data)
        self.assertIn(b"Low soil moisture", response.data)

        response = self.client.get("/history")
        self.assertIn(b"Tomato", response.data)
        self.assertIn(b"1.0 ac", response.data)
        self.assertIn(b"4/4 agents", response.data)
        self.assertIn(b"Data Analysis Agent", response.data)
        dashboard = self.client.get("/dashboard")
        self.assertIn(b"AI agent activity", dashboard.data)
        self.assertIn(b"Consider irrigating", dashboard.data)
        self.assertIn(b"Demo Random Forest prediction", dashboard.data)

        logout_token = self.token("/dashboard")
        self.client.post("/logout", data={"csrf_token": logout_token}, follow_redirects=True)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

        token = self.token("/login")
        response = self.client.post(
            "/login",
            data={
                "csrf_token": token,
                "email": "farmer@example.com",
                "password": "securepass123",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Good day", response.data)

        logout_token = self.token("/dashboard")
        self.client.post("/logout", data={"csrf_token": logout_token}, follow_redirects=True)
        self.register("another@example.com")
        self.assertEqual(self.client.get("/history").status_code, 200)
        self.assertIn(b"journal starts here", self.client.get("/history").data)
        self.assertEqual(self.client.get("/prediction/1").status_code, 404)

    def test_invalid_measurement_is_rejected_without_saving_prediction(self):
        self.register()
        token = self.token("/crop-details")
        response = self.client.post(
            "/crop-details",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "soil_type": "loamy",
                "field_area": "1",
                "soil_moisture": "101",
                "temperature": "34",
                "humidity": "45",
                "rainfall": "0",
                "growth_stage": "vegetative",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Soil moisture must be between 0 and 100", response.data)
        self.assertIn(b"journal starts here", self.client.get("/history").data)

    def test_missing_weather_input_is_reported_by_data_agent(self):
        self.register()
        token = self.token("/crop-details")
        response = self.client.post(
            "/crop-details",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "soil_type": "loamy",
                "field_area": "1",
                "soil_moisture": "18",
                "temperature": "34",
                "humidity": "",
                "rainfall": "0",
                "growth_stage": "vegetative",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Data Analysis Agent", response.data)
        self.assertIn(b"Missing values: humidity", response.data)
        self.assertIn(b"journal starts here", self.client.get("/history").data)

    def test_post_without_csrf_token_is_rejected(self):
        response = self.client.post("/login", data={"email": "x@example.com", "password": "nope"})
        self.assertEqual(response.status_code, 400)

    def test_coordinator_surfaces_prediction_agent_failure(self):
        coordinator = AgentCoordinator(
            DataAnalysisAgent(),
            PredictionAgent(),
            RecommendationAgent(),
            AlertAgent(),
        )
        field = {
            "crop_type": "tomato",
            "soil_type": "loamy",
            "growth_stage": "vegetative",
            "field_area": "1",
            "soil_moisture": "18",
            "temperature": "34",
            "humidity": "45",
            "rainfall": "0",
        }

        def missing_model():
            raise RuntimeError("The trained model is missing.")

        with self.assertRaises(AgentWorkflowError) as raised:
            coordinator.run(field, missing_model)

        self.assertEqual(raised.exception.status_code, 500)
        self.assertEqual(raised.exception.agent_results[-1]["agent"], "Prediction Agent")
        self.assertEqual(raised.exception.agent_results[-1]["status"], "failed")
        self.assertIn("trained model is missing", str(raised.exception))

    def test_analysis_warns_when_valid_input_is_outside_training_range(self):
        result = DataAnalysisAgent().analyze(
            {
                "crop_type": "tomato",
                "soil_type": "loamy",
                "growth_stage": "vegetative",
                "field_area": "1",
                "soil_moisture": "18",
                "temperature": "48",
                "humidity": "20",
                "rainfall": "0",
            }
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["warnings"]), 2)
        self.assertTrue(all("synthetic model training range" in warning for warning in result["warnings"]))

    def test_training_range_warning_is_displayed_in_prediction_and_dashboard(self):
        self.register()
        token = self.token("/crop-details")
        response = self.client.post(
            "/crop-details",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "soil_type": "loamy",
                "field_area": "1",
                "soil_moisture": "18",
                "temperature": "48",
                "humidity": "20",
                "rainfall": "0",
                "growth_stage": "vegetative",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"outside the synthetic model training range", response.data)
        self.assertIn(
            b"outside the synthetic model training range",
            self.client.get("/dashboard").data,
        )

    def test_crop_health_advisory_is_saved_and_visible_in_history(self):
        response = self.register()
        token = self.token("/crop-health")
        response = self.client.post(
            "/crop-health",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "severity": "moderate",
                "symptoms": ["curling", "sticky"],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/crop-health/", response.location)

        response = self.client.get(response.location)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"aphids or whiteflies", response.data.lower())
        self.assertIn(b"Medium risk", response.data)
        self.assertIn(b"non-chemical next steps", response.data.lower())
        self.assertIn(b"consult", response.data.lower())

        history = self.client.get("/crop-health")
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"Tomato", history.data)
        self.assertIn(b"Sticky leaves or honeydew", history.data)
        self.assertIn(b"Medium", history.data)

    def test_crop_health_validation_and_farmer_privacy(self):
        self.register()
        token = self.token("/crop-health")
        response = self.client.post(
            "/crop-health",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "severity": "severe",
                "symptoms": ["unknown_symptom"],
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"symptoms are not recognized", response.data)
        self.assertIn(
            b"saved crop health advisories will appear here",
            self.client.get("/crop-health").data.lower(),
        )

        token = self.token("/crop-health")
        response = self.client.post(
            "/crop-health",
            data={
                "csrf_token": token,
                "crop_type": "tomato",
                "severity": "mild",
                "symptoms": ["spots"],
            },
        )
        advisory_url = response.location

        self.client.post("/logout", data={"csrf_token": self.token("/dashboard")})
        token = self.token("/register")
        self.client.post(
            "/register",
            data={
                "csrf_token": token,
                "name": "Other Farmer",
                "email": "other@example.com",
                "password": "securepass123",
            },
        )
        self.assertEqual(self.client.get(advisory_url).status_code, 404)


if __name__ == "__main__":
    unittest.main()
