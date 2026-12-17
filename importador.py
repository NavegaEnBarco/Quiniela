"""Descarga mensual de La Quiniela. https://loteriasapi.com/docs/results"""
import calendar
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

URL = "https://api.loteriasapi.com/api/v1/results/quiniela/range"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # Nunca reenviar la cabecera de autenticación.


def fetch(start, stop, page):
    key = os.environ["LOTERIAS_API_KEY"].strip()
    query = urllib.parse.urlencode({"from": start, "to": stop, "page": page, "limit": 10})
    request = urllib.request.Request(URL + "?" + query, headers={
        "X-API-Key": key, "Accept": "application/json",
    })
    with urllib.request.build_opener(NoRedirect).open(request, timeout=45) as response:
        payload = json.load(response)
    if key in json.dumps(payload, ensure_ascii=False):
        raise ValueError
    return payload


def month(start, stop):
    rows = []
    seen = set()
    page = 1
    total = None
    while True:
        payload = fetch(start, stop, page)
        meta = payload["meta"]
        batch = payload["data"]
        if total is None:
            total = meta["total"]
        if (payload.get("success") is not True or not isinstance(batch, list)
                or meta["page"] != page or meta["total"] != total):
            raise ValueError
        for row in batch:
            day = date.fromisoformat(row["drawDate"][:10])
            identity = row.get("id") or json.dumps(row, sort_keys=True)
            if (not start <= day <= stop or row["game"]["slug"] != "quiniela"
                    or identity in seen or not (row.get("resultData") or row.get("combination"))):
                raise ValueError
            seen.add(identity)
            rows.append(row)
        if meta["hasNext"] is False:
            if len(rows) != total:
                raise ValueError
            return {"success": True, "data": rows, "meta": {"total": total}}
        if meta["hasNext"] is not True or not batch or len(rows) >= total:
            raise ValueError
        page += 1


def official(start, stop):
    """SELAE publica los sorteos celebrados sin autenticación."""
    query = urllib.parse.urlencode({
        "game_id": "LAQU", "celebrados": "true",
        "fechaInicioInclusiva": start.strftime("%Y%m%d"),
        "fechaFinInclusiva": stop.strftime("%Y%m%d"),
    })
    url = "https://www.loteriasyapuestas.es/servicios/buscadorSorteos?" + query
    with urllib.request.urlopen(url, timeout=45) as response:
        draws = json.load(response)
    rows = []
    ids = set()
    for draw in draws:
        day = date.fromisoformat(draw["fecha_sorteo"][:10])
        if draw["combinacion"] is None:
            print(day, "sin combinación publicada")
            continue
        signs = draw["combinacion"].split(" - ")
        if (draw["game_id"] != "LAQU" or not start <= day <= stop
                or draw["id_sorteo"] in ids or len(signs) != 15):
            raise ValueError
        ids.add(draw["id_sorteo"])
        rows.append({"id": draw["id_sorteo"], "game": {"slug": "quiniela"},
                     "drawDate": day.isoformat(), "combination": signs,
                     "resultData": draw, "source": "SELAE"})
    return {"success": True, "data": rows, "meta": {"total": len(rows), "source": "SELAE"}}


def download(end, output):
    start = date(2021, 1, 1)
    counts = {}
    source = month
    with TemporaryDirectory(dir=output.parent) as tmp:
        while start <= end:
            stop = min(end, start.replace(day=calendar.monthrange(start.year, start.month)[1]))
            print(start, stop, flush=True)
            try:
                result = source(start, stop)
            except urllib.error.HTTPError as error:
                if error.code != 403 or source is not month:
                    raise
                print("HTTP 403 de Loterías API. Consultando SELAE sin credenciales.")
                source = official
                result = source(start, stop)
            counts[start.year] = counts.get(start.year, 0) + len(result["data"])
            path = Path(tmp) / f"{start}_{stop}.json"
            path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            start = stop + timedelta(days=1)
        for year, count in counts.items():
            print(year, count, "resultados")
            if not count and (year < end.year or end.month > 1):
                raise ValueError
        if output.exists() and any(output.iterdir()):
            sys.exit("El directorio de salida contiene archivos. Usa un directorio limpio.")
        Path(tmp).rename(output)


if __name__ == "__main__":
    if not os.getenv("LOTERIAS_API_KEY", "").strip():
        sys.exit("Falta LOTERIAS_API_KEY")
    try:
        download(datetime.now(ZoneInfo("Europe/Madrid")).date(), Path("output"))
    except urllib.error.HTTPError as error:
        hint = {401: "Revisa la clave", 403: "Acceso denegado",
                429: "Cuota agotada o límite de peticiones"}.get(error.code, "Error de API")
        sys.exit(f"HTTP {error.code}: {hint}")
    except OSError:
        sys.exit("Error de conexión o escritura")
    except Exception:
        sys.exit("Respuesta inválida o histórico incompleto")
