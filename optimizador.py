"""Optimizador de mezcla modelo/mercado sin ajustar sobre el periodo de prueba."""
import argparse
import json
from pathlib import Path

from backtesting import OUTCOMES, LABELS, score_metrics
from motor_predictivo import predict_match


def blend(model, market, market_weight):
    if not market:
        return dict(model)
    return {
        label: (1 - market_weight) * model[label] + market_weight * market[label]
        for label in LABELS
    }


def historical_rows(matches, min_history=6):
    finished = [
        m for m in matches
        if m.get("status") == "finished"
        and m.get("result") in OUTCOMES
        and m.get("date")
        and m.get("home_goals") is not None
        and m.get("away_goals") is not None
    ]
    finished.sort(key=lambda m: (m["competition"], m["date"], m["home_team"], m["away_team"]))
    rows = []
    for target in finished:
        pred = predict_match(target, finished)
        if pred.get("status") != "ok" or pred.get("history_matches", 0) < min_history:
            continue
        rows.append({
            "competition": target["competition"],
            "season": target.get("season"),
            "date": target["date"],
            "actual": OUTCOMES[target["result"]],
            "model_probabilities": pred["model_probabilities"],
            "market_probabilities": pred["market_probabilities"],
        })
    return rows


def optimize_weight(train_rows, weights=None):
    weights = weights if weights is not None else [i / 20 for i in range(0, 21)]
    if not train_rows:
        raise ValueError("No hay predicciones de entrenamiento válidas")
    candidates = []
    for weight in weights:
        evaluated = []
        for row in train_rows:
            evaluated.append({
                "actual": row["actual"],
                "p": blend(row["model_probabilities"], row["market_probabilities"], weight),
            })
        metrics = score_metrics(evaluated, "p")
        candidates.append({"market_weight": weight, "brier": metrics["brier"], "n": metrics["n"]})
    # Desempate conservador: menor peso de mercado.
    best = min(candidates, key=lambda x: (x["brier"], x["market_weight"]))
    return best, candidates


def evaluate_holdout(rows, weight):
    evaluated = []
    for row in rows:
        evaluated.append({
            "actual": row["actual"],
            "model": row["model_probabilities"],
            "combined": blend(row["model_probabilities"], row["market_probabilities"], weight),
            "market": row["market_probabilities"],
        })
    return {
        "n": len(evaluated),
        "model_only": score_metrics(evaluated, "model"),
        "optimized_combination": score_metrics(evaluated, "combined"),
        "market_only": score_metrics(evaluated, "market"),
    }


def run_optimization(matches, holdout_season, min_history=6):
    rows = historical_rows(matches, min_history)
    train = [r for r in rows if r.get("season") and r["season"] < holdout_season]
    test = [r for r in rows if r.get("season") == holdout_season]
    if not train:
        raise ValueError("No hay temporadas anteriores para entrenar")
    if not test:
        raise ValueError("No hay partidos evaluables en la temporada de prueba")
    best, candidates = optimize_weight(train)
    return {
        "protocol": "season_holdout_weight_optimization",
        "holdout_season": holdout_season,
        "training_seasons": sorted({r["season"] for r in train}),
        "training_matches": len(train),
        "holdout_matches": len(test),
        "selected_market_weight": best["market_weight"],
        "training_best_brier": best["brier"],
        "holdout_metrics": evaluate_holdout(test, best["market_weight"]),
        "weight_search": candidates,
        "warning": "El peso se selecciona solo con temporadas anteriores. No modificarlo tras observar el holdout y reutilizar el mismo holdout como si fuera una prueba nueva.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    parser.add_argument("--holdout-season", required=True)
    parser.add_argument("--min-history", type=int, default=6)
    parser.add_argument("--output", type=Path, default=Path("optimizacion.json"))
    args = parser.parse_args()
    matches = []
    for name in args.files:
        matches.extend(json.loads(Path(name).read_text(encoding="utf-8")))
    report = run_optimization(matches, args.holdout_season, args.min_history)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("training_matches", "holdout_matches", "selected_market_weight", "holdout_metrics")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
