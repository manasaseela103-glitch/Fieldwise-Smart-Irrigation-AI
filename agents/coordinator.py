from agents.data_analysis_agent import AgentInputError


class AgentWorkflowError(RuntimeError):
    def __init__(self, message, agent_results, status_code):
        super().__init__(message)
        self.agent_results = agent_results
        self.status_code = status_code


class AgentCoordinator:
    def __init__(self, data_agent, prediction_agent, recommendation_agent, alert_agent):
        self.data_agent = data_agent
        self.prediction_agent = prediction_agent
        self.recommendation_agent = recommendation_agent
        self.alert_agent = alert_agent

    def run(self, raw_values, model_loader):
        agent_results = []
        try:
            analysis = self.data_agent.analyze(raw_values)
            agent_results.append(analysis)
            model_bundle = model_loader()
            prediction = self.prediction_agent.predict(analysis["validated_inputs"], model_bundle)
            agent_results.append(prediction)
            recommendation = self.recommendation_agent.recommend(
                analysis["validated_inputs"], prediction
            )
            agent_results.append(recommendation)
            alert = self.alert_agent.create_alerts(
                analysis["validated_inputs"], recommendation
            )
            agent_results.append(alert)
        except Exception as error:
            failed_agent = getattr(error, "agent_name", None) or self._next_agent_name(len(agent_results))
            failed_result = {
                "agent": failed_agent,
                "status": "failed",
                "error": str(error),
            }
            if getattr(error, "missing_values", None):
                failed_result["missing_values"] = error.missing_values
            agent_results.append(failed_result)
            status_code = 400 if isinstance(error, AgentInputError) else 500
            raise AgentWorkflowError(str(error), agent_results, status_code) from error

        return {
            "workflow_status": "completed",
            "model_version": prediction["model_version"],
            "requires_irrigation": prediction["requires_irrigation"],
            "predicted_moisture": recommendation["predicted_moisture"],
            "water_litres": recommendation["water_litres"],
            "recommended_time": recommendation["recommended_time"],
            "priority": recommendation["priority"],
            "explanation": recommendation["explanation"],
            "alerts": alert["alerts"],
            "agent_results": agent_results,
        }

    @staticmethod
    def _next_agent_name(completed_count):
        names = [
            "Data Analysis Agent",
            "Prediction Agent",
            "Recommendation Agent",
            "Alert Agent",
        ]
        return names[min(completed_count, len(names) - 1)]
