"""Motor probabilístico 1-X-2 sin fuga de información.

Modelo base interpretable: tasas de gol con suavizado, ventaja local,
Poisson independiente y combinación opcional con cuotas prepartido.
"""
import argparse
import json
import math
from datetime import date
from pathlib import Path


def poisson_pmf(k, rate):
    return math.exp(-rate) * rate ** k / math.factorial(k)


def normalize(values):
    total = sum(values)
    if total <= 0:
        raise ValueError("No se pueden normalizar probabilidades nulas")
    return [v / total for v in values]


def odds_probabilities(odds):
    keys = ("home", "draw", "away")
    if not odds or any(odds.get(k) is None or odds[k] <= 1 for k in keys):
        return None
    return normalize([1 / odds[k] for k in keys])


def prior_matches(matches, target):
    """Solo partidos terminados anteriores al encuentro objetivo."""
    return [
        m for m in matches
        if m.get("competition") == target.get("competition")
        and m.get("status") == "finished"
        and m.get("date") and m["date"] < target["date"]
        and m.get("home_goals") is not None and m.get("away_goals") is not None
    ]


def team_rates(matches, team, venue, league_home, league_away, window=10):
    rows = []
    for m in matches:
        if m["home_team"] == team:
            rows.append((m["date"], True, m["home_goals"], m["away_goals"]))
        elif m["away_team"] == team:
            rows.append((m["date"], False, m["away_goals"], m["home_goals"]))
    # Seleccionar los últimos encuentros en la misma condición (local/visitante).
    rows = sorted(rows, key=lambda x: x[0])
    if venue == "home":
        relevant = [(gf, ga) for _, home, gf, ga in rows if home][-window:]
        base_for, base_against = league_home, league_away
    else:
        relevant = [(gf, ga) for _, home, gf, ga in rows if not home][-window:]
        base_for, base_against = league_away, league_home
    # Prior de 3 partidos equivalentes para estabilizar muestras pequeñas.
    n = len(relevant)
    gf = (sum(x[0] for x in relevant) + 3 * base_for) / (n + 3)
    ga = (sum(x[1] for x in relevant) + 3 * base_against) / (n + 3)
    return gf, ga, n


def predict_match(target, history, max_goals=8, odds_weight=0.35):
    past = prior_matches(history, target)
    if len(past) < 6:
        return {"status": "insufficient_history", "history_matches": len(past)}
    league_home = sum(m["home_goals"] for m in past) / len(past)
    league_away = sum(m["away_goals"] for m in past) / len(past)
    if league_home <= 0 or league_away <= 0:
        return {"status": "invalid_goal_baseline", "history_matches": len(past)}
    h_for, h_against, h_n = team_rates(past, target["home_team"], "home", league_home, league_away)
    a_for, a_against, a_n = team_rates(past, target["away_team"], "away", league_home, league_away)
    home_rate = max(0.05, h_for * a_against / league_away)
    away_rate = max(0.05, a_for * h_against / league_home)
    home_score = draw_score = away_score = 0.0
    for hg in range(max_goals + 1):
        ph = poisson_pmf(hg, home_rate)
        for ag in range(max_goals + 1):
            p = ph * poisson_pmf(ag, away_rate)
            if hg > ag:
                home_score += p
            elif hg == ag:
                draw_score += p
            else:
                away_score += p
    model = normalize([home_score, draw_score, away_score])
    market = odds_probabilities(target.get("odds"))
    if market:
        probs = normalize([
            model[i] * (1 - odds_weight) + market[i] * odds_weight
            for i in range(3)
        ])
    else:
        probs = model
    labels = ("1", "X", "2")
    return {
        "status": "ok", "competition": target["competition"],
        "date": target["date"], "home_team": target["home_team"],
        "away_team": target["away_team"],
        "probabilities": dict(zip(labels, [round(x, 6) for x in probs])),
        "model_probabilities": dict(zip(labels, [round(x, 6) for x in model])),
        "market_probabilities": dict(zip(labels, [round(x, 6) for x in market])) if market else None,
        "expected_goals": {"home": round(home_rate, 3), "away": round(away_rate, 3)},
        "history_matches": len(past), "home_sample": h_n, "away_sample": a_n,
        "method": "smoothed_team_rates+independent_poisson" + ("+market_blend" if market else ""),
        "data_cutoff_exclusive": target["date"],
    }


def predict_files(files, output):
    matches = []
    for path in files:
        matches.extend(json.loads(Path(path).read_text(encoding="utf-8")))
    targets = [m for m in matches if m.get("status") == "scheduled"]
    predictions = []
    for target in targets:
        predictions.append(predict_match(target, matches))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(predictions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", help="JSON de importar_ligas.py")
    parser.add_argument("--output", type=Path, default=Path("predicciones.json"))
    args = parser.parse_args()
    print(f"Predicciones generadas: {predict_files(args.files, args.output)} -> {args.output}")
