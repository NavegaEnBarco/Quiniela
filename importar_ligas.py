"""Importa resultados y cuotas de LaLiga y Premier League desde football-data.co.uk.

No escribe en PostgreSQL: genera JSON normalizado y auditable para una fase
posterior de carga. No inventa jornadas; la fuente CSV no proporciona matchday.
"""
import csv
import io
import json
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://www.football-data.co.uk/mmz4281/{season}/{division}.csv"
LEAGUES = {"LALIGA": "SP1", "EPL": "E0"}


def season_code(start_year: int) -> str:
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def parse_date(value: str):
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%d/%m/%y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Fecha no reconocida: {value!r}")


def number(value):
    value = (value or "").strip()
    return float(value) if value else None


def normalize_csv(raw: str, competition: str, season: str, source_url: str):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
    required = {"Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("CSV sin columnas esenciales")
    rows, seen = [], set()
    for line, row in enumerate(reader, start=2):
        day = parse_date(row.get("Date", ""))
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        if not day or not home or not away:
            continue
        hg, ag = number(row.get("FTHG")), number(row.get("FTAG"))
        result = (row.get("FTR") or "").strip().upper()
        status = "finished" if hg is not None and ag is not None and result in {"H", "D", "A"} else "scheduled"
        if status == "finished":
            expected = "H" if hg > ag else "A" if hg < ag else "D"
            if result != expected or hg < 0 or ag < 0:
                raise ValueError(f"Resultado inconsistente en línea {line}")
        else:
            hg = ag = None
            result = None
        identity = (day, home.casefold(), away.casefold())
        if identity in seen:
            raise ValueError(f"Partido duplicado en línea {line}: {identity}")
        seen.add(identity)
        rows.append({
            "competition": competition, "season": season, "date": day,
            "home_team": home, "away_team": away, "status": status,
            "home_goals": int(hg) if hg is not None else None,
            "away_goals": int(ag) if ag is not None else None,
            "result": result,
            "odds": {
                "home": number(row.get("AvgH")) or number(row.get("B365H")),
                "draw": number(row.get("AvgD")) or number(row.get("B365D")),
                "away": number(row.get("AvgA")) or number(row.get("B365A")),
            },
            "matchday": None,
            "source": "football-data.co.uk", "source_url": source_url,
        })
    return rows


def download_season(start_year: int, output: Path):
    season = season_code(start_year)
    output.mkdir(parents=True, exist_ok=True)
    summary = {}
    for competition, division in LEAGUES.items():
        url = BASE.format(season=season, division=division)
        request = urllib.request.Request(url, headers={"User-Agent": "QuinielaAI/1.0"})
        with urllib.request.urlopen(request, timeout=45) as response:
            raw = response.read().decode("latin-1")
        rows = normalize_csv(raw, competition, f"{start_year}-{start_year + 1}", url)
        path = output / f"{competition}_{season}.json"
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        summary[competition] = {"rows": len(rows), "file": str(path), "source": url}
    return summary


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--seasons", type=int, default=5, help="Temporadas, incluida la actual")
    parser.add_argument("--end-year", type=int, default=datetime.now().year if datetime.now().month >= 7 else datetime.now().year - 1)
    parser.add_argument("--output", type=Path, default=Path("football_output"))
    args = parser.parse_args()
    for year in range(args.end_year - args.seasons + 1, args.end_year + 1):
        try:
            print(json.dumps(download_season(year, args.output), ensure_ascii=False))
        except Exception as exc:
            raise SystemExit(f"Falló temporada {year}-{year + 1}: {type(exc).__name__}: {exc}")
