import unittest
from motor_predictivo import odds_probabilities, predict_match

class PredictionEngineTests(unittest.TestCase):
    def setUp(self):
        self.history = []
        # 12 partidos terminados previos, ambos equipos con historial de local/visitante.
        for i in range(12):
            self.history.append({
                "competition": "EPL", "date": f"2026-08-{i+1:02d}",
                "status": "finished", "home_team": "Arsenal" if i % 2 == 0 else "Other",
                "away_team": "Other" if i % 2 == 0 else "Arsenal",
                "home_goals": 2 if i % 2 == 0 else 0,
                "away_goals": 0 if i % 2 == 0 else 1,
            })
            self.history.append({
                "competition": "EPL", "date": f"2026-09-{i+1:02d}",
                "status": "finished", "home_team": "Chelsea" if i % 2 == 0 else "Other2",
                "away_team": "Other2" if i % 2 == 0 else "Chelsea",
                "home_goals": 0 if i % 2 == 0 else 1,
                "away_goals": 1 if i % 2 == 0 else 0,
            })
    def test_market_probabilities_normalized(self):
        p = odds_probabilities({"home": 2.0, "draw": 3.0, "away": 4.0})
        self.assertAlmostEqual(sum(p), 1.0)
    def test_prediction_sums_to_one_and_uses_past_only(self):
        target = {"competition":"EPL","date":"2026-10-01","status":"scheduled",
                  "home_team":"Arsenal","away_team":"Chelsea",
                  "odds":{"home":2.1,"draw":3.2,"away":3.5}}
        result = predict_match(target, self.history)
        self.assertEqual(result["status"], "ok")
        self.assertAlmostEqual(sum(result["probabilities"].values()), 1.0, places=5)
        self.assertEqual(result["data_cutoff_exclusive"], target["date"])
        self.assertIsNotNone(result["market_probabilities"])
    def test_future_results_not_used(self):
        target = {"competition":"EPL","date":"2026-10-01","status":"scheduled",
                  "home_team":"Arsenal","away_team":"Chelsea"}
        future = self.history + [{
            "competition":"EPL","date":"2026-10-02","status":"finished",
            "home_team":"Arsenal","away_team":"Chelsea","home_goals":9,"away_goals":0
        }]
        a = predict_match(target, self.history)
        b = predict_match(target, future)
        self.assertEqual(a["probabilities"], b["probabilities"])
    def test_insufficient_history(self):
        target = {"competition":"EPL","date":"2026-10-01","home_team":"A","away_team":"B"}
        self.assertEqual(predict_match(target, [])["status"], "insufficient_history")

if __name__ == "__main__":
    unittest.main()
