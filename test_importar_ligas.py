import unittest
from importar_ligas import normalize_csv, season_code

class LeagueImportTests(unittest.TestCase):
    def test_season_code(self):
        self.assertEqual(season_code(2026), "2627")

    def test_normalizes_results_odds_and_scheduled(self):
        raw = (
            "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,AvgH,AvgD,AvgA\n"
            "20/12/26,Arsenal,Chelsea,2,1,H,1.8,3.5,4.2\n"
            "27/12/26,Everton,Leeds,,,,\n"
        )
        rows = normalize_csv(raw, "EPL", "2026-2027", "https://example.test/E0.csv")
        self.assertEqual(rows[0]["status"], "finished")
        self.assertEqual(rows[0]["result"], "H")
        self.assertEqual(rows[0]["odds"]["home"], 1.8)
        self.assertEqual(rows[1]["status"], "scheduled")
        self.assertIsNone(rows[1]["home_goals"])
        self.assertIsNone(rows[0]["matchday"])

    def test_rejects_inconsistent_result(self):
        raw = "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n20/12/26,A,B,2,1,A\n"
        with self.assertRaises(ValueError):
            normalize_csv(raw, "EPL", "2026-2027", "https://example.test")

    def test_rejects_duplicate(self):
        raw = (
            "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"
            "20/12/26,A,B,1,0,H\n20/12/26,A,B,2,0,H\n"
        )
        with self.assertRaises(ValueError):
            normalize_csv(raw, "EPL", "2026-2027", "https://example.test")

if __name__ == "__main__":
    unittest.main()
