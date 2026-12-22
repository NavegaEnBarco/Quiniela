import unittest

from backtesting import run_backtest, score_metrics


class BacktestingTests(unittest.TestCase):
    def test_metrics_known_example(self):
        rows = [
            {"actual": "1", "p": {"1": 0.8, "X": 0.1, "2": 0.1}},
            {"actual": "X", "p": {"1": 0.2, "X": 0.6, "2": 0.2}},
        ]
        metrics = score_metrics(rows, "p")
        self.assertEqual(metrics["n"], 2)
        self.assertEqual(metrics["accuracy"], 1.0)
        self.assertGreater(metrics["log_loss"], 0)

    def test_walk_forward_excludes_same_day_and_future_results(self):
        matches = []
        # Historical games on distinct days, enough to pass the six-match threshold.
        for i in range(1, 13):
            matches.append({
                "competition": "EPL", "season": "2025-2026",
                "date": f"2025-08-{i:02d}", "status": "finished",
                "home_team": "A", "away_team": f"Rival{i}",
                "home_goals": 2, "away_goals": 0, "result": "H",
                "odds": {"home": 2.0, "draw": 3.2, "away": 4.0},
            })
        # Target match to evaluate, and an extreme result on the same day.
        matches.extend([
            {"competition": "EPL", "season": "2025-2026",
             "date": "2025-08-20", "status": "finished",
             "home_team": "A", "away_team": "B", "home_goals": 1,
             "away_goals": 0, "result": "H",
             "odds": {"home": 2.0, "draw": 3.2, "away": 4.0}},
            {"competition": "EPL", "season": "2025-2026",
             "date": "2025-08-20", "status": "finished",
             "home_team": "B", "away_team": "A", "home_goals": 0,
             "away_goals": 9, "result": "A", "odds": None},
        ])
        report = run_backtest(matches)
        self.assertEqual(report["method"], "chronological_walk_forward")
        self.assertEqual(report["overall"]["evaluated_matches"], 8)
        self.assertEqual(report["date_cutoff"], "strictly_before_target_date; same-day matches excluded")

    def test_no_evaluations_when_history_is_insufficient(self):
        report = run_backtest([{
            "competition": "EPL", "date": "2025-08-01",
            "status": "finished", "home_team": "A", "away_team": "B",
            "home_goals": 1, "away_goals": 0, "result": "H",
        }])
        self.assertEqual(report["overall"]["evaluated_matches"], 0)
        self.assertIsNone(report["overall"]["model_only"]["brier"])


    def test_holdout_season_uses_previous_seasons_as_history(self):
        matches = []
        for i in range(1, 9):
            matches.append({
                "competition": "EPL", "season": "2024-2025",
                "date": f"2024-08-{i:02d}", "status": "finished",
                "home_team": "A", "away_team": f"Old{i}",
                "home_goals": 1, "away_goals": 0, "result": "H",
            })
        for i in range(1, 4):
            matches.append({
                "competition": "EPL", "season": "2025-2026",
                "date": f"2025-08-{i:02d}", "status": "finished",
                "home_team": "A", "away_team": f"New{i}",
                "home_goals": 1, "away_goals": 0, "result": "H",
            })
        report = run_backtest(matches, test_season="2025-2026")
        self.assertEqual(report["test_season"], "2025-2026")
        self.assertGreater(report["overall"]["evaluated_matches"], 0)
        self.assertTrue(all(x["season"] == "2025-2026" for x in report["evaluations"]))


if __name__ == "__main__":
    unittest.main()
