import urllib.request, urllib.parse, json, concurrent.futures, datetime
from pathlib import Path
p=Path("Turk-TV-V2.m3u")
lines=p.read_text().splitlines()
def probe(url, depth=0):
    if depth>3: return False
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req,timeout=12) as r:
            data=r.read(262144).decode("utf-8-sig",errors="replace")
            base=r.geturl()
        if not data.startswith("#EXTM3U"): return False
        items=[x.strip() for x in data.splitlines() if x.strip() and not x.startswith("#")]
        if "#EXT-X-STREAM-INF" in data:
            return any(probe(urllib.parse.urljoin(base,x),depth+1) for x in items[:2])
        if "#EXTINF" not in data or not items: return False
        req=urllib.request.Request(urllib.parse.urljoin(base,items[-1]),headers={"User-Agent":"Mozilla/5.0","Range":"bytes=0-1023"})
        with urllib.request.urlopen(req,timeout=12) as r: return bool(r.read(1024))
    except Exception: return False
alternatives=json.loads(Path("alternatives.json").read_text())
protected={"TRT 1","TRT Haber","Kanal D"}
entries=[(i,lines[i].rsplit(",",1)[-1],lines[i+1]) for i in range(len(lines)-1) if lines[i].startswith("#EXTINF")]
def check(e):
    i,name,url=e
    if probe(url): return (i,name,url,True,False)
    if name not in protected:
        for alt in alternatives.get(name,[]):
            if alt!=url and alt.startswith("https://") and probe(alt) and probe(alt):
                return (i,name,alt,True,True)
    return (i,name,url,False,False)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results=list(pool.map(check,entries))
for i,name,url,ok,changed in results:
    if changed: lines[i+1]=url
if any(x[4] for x in results):
    p.write_bytes(("\r\n".join(lines)+"\r\n").encode("utf-8"))
report={"checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"channels":[{"name":name,"reachable":ok,"changed":changed,"protected":name in protected} for i,name,url,ok,changed in results]}
Path("status.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
