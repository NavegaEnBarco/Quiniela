"""Backtesting cronologico walk-forward para el motor 1-X-2.

Cada partido se evalua usando solo resultados de fechas anteriores. No se
barajan datos ni se ajustan parametros sobre el conjunto evaluado.
"""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from motor_predictivo import predict_match

OUTCOMES = {"H": "1", "D": "X", "A": "2"}
LABELS = ("1", "X", "2")


def score_metrics(rows, probability_key):
    usable = [r for r in rows if r.get(probability_key)]
    if not usable:
        return {"n": 0, "accuracy": None, "brier": None, "log_loss": None}
    correct = 0
    brier_total = 0.0
    log_total = 0.0
    for row in usable:
        probs = row[probability_key]
        actual = row["actual"]
        predicted = max(LABELS, key=lambda label: probs[label])
        correct += predicted == actual
        for label in LABELS:
            p = min(1 - 1e-15, max(1e-15, float(probs[label])))
            y = 1.0 if label == actual else 0.0
            brier_total += (p - y) ** 2
            if y:
                log_total -= math.log(p)
    n = len(usable)
    return {
        "n": n,
        "accuracy": round(correct / n, 6),
        "brier": round(brier_total / n, 6),
        "log_loss": round(log_total / n, 6),
    }


def confidence_calibration(rows, probability_key="probabilities", bins=10):
    usable = [r for r in rows if r.get(probability_key)]
    output = []
    for i in range(bins):
        low, high = i / bins, (i + 1) / bins
        group = []
        for row in usable:
            probs = row[probability_key]
            label = max(LABELS, key=lambda item: probs[item])
            confidence = float(probs[label])
            if low <= confidence < high or (i == bins - 1 and confidence == 1):
                group.append((confidence, label == row["actual"]))
        if group:
            output.append({
                "range": f"{low:.1f}-{high:.1f}",
                "n": len(group),
                "mean_confidence": round(sum(x[0] for x in group) / len(group), 6),
                "observed_accuracy": round(sum(x[1] for x in group) / len(group), 6),
            })
    return output


def run_backtest(matches, min_history=6, test_season=None):
    finished = [
        m for m in matches
        if m.get("status") == "finished"
        and m.get("result") in OUTCOMES
        and m.get("date")
        and m.get("home_goals") is not None
        and m.get("away_goals") is not None
    ]
    finished.sort(key=lambda m: (m["competition"], m["date"], m["home_team"], m["away_team"]))
    evaluations = []
    for target in finished:
        if test_season and target.get("season") != test_season:
            continue
        result = predict_match(target, finished)
        if result.get("status") != "ok" or result.get("history_matches", 0) < min_history:
            continue
        evaluations.append({
            "competition": target["competition"],
            "season": target.get("season"),
            "date": target["date"],
            "home_team": target["home_team"],
            "away_team": target["away_team"],
            "actual": OUTCOMES[target["result"]],
            "model_probabilities": result["model_probabilities"],
            "combined_probabilities": result["probabilities"],
            "market_probabilities": result["market_probabilities"],
            "history_matches": result["history_matches"],
        })

    def summarize(rows):
        return {
            "evaluated_matches": len(rows),
            "model_only": score_metrics(rows, "model_probabilities"),
            "model_plus_market": score_metrics(rows, "combined_probabilities"),
            "market_only": score_metrics(rows, "market_probabilities"),
            "calibration_model_plus_market": confidence_calibration(rows, "combined_probabilities"),
        }

    by_competition = {}
    for competition in sorted({r["competition"] for r in evaluations}):
        rows = [r for r in evaluations if r["competition"] == competition]
        by_competition[competition] = summarize(rows)
    by_season = {}
    for season in sorted({r["season"] for r in evaluations if r.get("season")}):
        rows = [r for r in evaluations if r.get("season") == season]
        by_season[season] = summarize(rows)
    return {
        "method": "chronological_walk_forward",
        "min_history": min_history,
        "test_season": test_season,
        "date_cutoff": "strictly_before_target_date; same-day matches excluded",
        "warning": "Exploratory historical evaluation; not proof of future profitability.",
        "overall": summarize(evaluations),
        "by_competition": by_competition,
        "by_season": by_season,
        "evaluations": evaluations,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", help="JSON normalizados de importar_ligas.py")
    parser.add_argument("--output", type=Path, default=Path("backtesting.json"))
    parser.add_argument("--min-history", type=int, default=6)
    parser.add_argument("--test-season", help="Evalúa solo esta temporada como periodo de prueba")
    args = parser.parse_args()
    matches = []
    for filename in args.files:
        matches.extend(json.loads(Path(filename).read_text(encoding="utf-8")))
    report = run_backtest(matches, args.min_history, args.test_season)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["overall"], ensure_ascii=False, indent=2))
    print(f"Informe guardado en {args.output}")


if __name__ == "__main__":
    main()
