import os, json, datetime, urllib.request, urllib.parse, pathlib, sys
key=os.environ.get("LOTERIAS_API_KEY")
if not key: sys.exit("Missing LOTERIAS_API_KEY")
out=pathlib.Path("output"); out.mkdir(exist_ok=True)
start=datetime.date(2021,8,1); end=datetime.date(2026,12,16)
base="https://api.loteriasapi.com/v1/results/quiniela"
while start<=end:
    stop=min(end,(start.replace(day=28)+datetime.timedelta(days=4)).replace(day=1)-datetime.timedelta(days=1))
    url=base+"?"+urllib.parse.urlencode({"from":start.isoformat(),"to":stop.isoformat()})
    with urllib.request.urlopen(urllib.request.Request(url,headers={"x-api-key":key,"Accept":"application/json"}),timeout=45) as r:
        data=json.load(r)
    (out/f"{start}_{stop}.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    print(start,stop,"JSON received",flush=True)
    start=stop+datetime.timedelta(days=1)
