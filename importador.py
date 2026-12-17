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


def download(end, output):
    start = date(2021, 1, 1)
    counts = {}
    with TemporaryDirectory(dir=output.parent) as tmp:
        while start <= end:
            stop = min(end, start.replace(day=calendar.monthrange(start.year, start.month)[1]))
            print(start, stop, flush=True)
            result = month(start, stop)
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
    for start, stop in [(date(2021,1,1),date(2021,1,31)),(date.today()-timedelta(days=14),date.today())]:
        try:
            data = fetch(start, stop, 1)
            print(start, "OK", isinstance(data.get("data"),list), len(data.get("data",[])), "meta", "meta" in data)
        except urllib.error.HTTPError as error:
            body = error.read(8192).decode("utf8","ignore").lower()
            print(start, "HTTP", error.code, [word for word in ("hist","plan","subscription","upgrade","limit","api key","forbidden","cloudflare","range","premium","free","fecha","days","year","month","access","permission") if word in body])
        except Exception:
            print("Error de formato o red")
