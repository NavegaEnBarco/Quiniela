import unittest

from optimizador import blend, optimize_weight, run_optimization


class OptimizerTests(unittest.TestCase):
    def test_blend_preserves_probability_sum(self):
        model = {"1": 0.6, "X": 0.25, "2": 0.15}
        market = {"1": 0.4, "X": 0.3, "2": 0.3}
        result = blend(model, market, 0.25)
        self.assertAlmostEqual(sum(result.values()), 1.0)

    def test_optimizer_selects_zero_market_weight_when_model_is_perfect(self):
        rows = [
            {"actual": "1", "model_probabilities": {"1": .98, "X": .01, "2": .01},
             "market_probabilities": {"1": .01, "X": .01, "2": .98}},
            {"actual": "X", "model_probabilities": {"1": .01, "X": .98, "2": .01},
             "market_probabilities": {"1": .98, "X": .01, "2": .01}},
        ]
        best, candidates = optimize_weight(rows)
        self.assertEqual(best["market_weight"], 0.0)
        self.assertEqual(len(candidates), 21)

    def test_holdout_is_not_used_to_select_weight(self):
        matches = []
        for i in range(1, 13):
            matches.append({
                "competition": "EPL", "season": "2024-2025",
                "date": f"2024-08-{i:02d}", "status": "finished",
                "home_team": "A", "away_team": f"R{i}",
                "home_goals": 2, "away_goals": 0, "result": "H",
                "odds": {"home": 2.0, "draw": 3.2, "away": 4.0},
            })
        for i in range(1, 4):
            matches.append({
                "competition": "EPL", "season": "2025-2026",
                "date": f"2025-08-{i:02d}", "status": "finished",
                "home_team": "A", "away_team": f"T{i}",
                "home_goals": 1, "away_goals": 0, "result": "H",
                "odds": {"home": 2.0, "draw": 3.2, "away": 4.0},
            })
        report = run_optimization(matches, "2025-2026")
        self.assertEqual(report["holdout_season"], "2025-2026")
        self.assertEqual(report["training_seasons"], ["2024-2025"])
        self.assertGreater(report["training_matches"], 0)
        self.assertGreater(report["holdout_matches"], 0)


if __name__ == "__main__":
    unittest.main()
