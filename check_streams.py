import concurrent.futures, datetime, json, subprocess, shutil, time
from pathlib import Path
p=Path("Turk-TV-V2.m3u")
lines=p.read_text().splitlines()
if not shutil.which("ffmpeg"):
    raise RuntimeError("ffmpeg unavailable")
def probe(url):
    start=time.monotonic()
    try:
        proc=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-rw_timeout","10000000","-user_agent","Mozilla/5.0","-i",url,"-map","0:v:0","-an","-t","8","-progress","pipe:1","-nostats","-f","null","-"],capture_output=True,text=True,timeout=45)
        frames=[int(s.split("=")[1].strip()) for s in proc.stdout.splitlines() if s.startswith("frame=")]
        duration=[int(s.split("=")[1]) for s in proc.stdout.splitlines() if s.startswith("out_time_us=") and s.split("=")[1].isdigit()]
        ok=proc.returncode==0 and max(frames,default=0)>=24 and max(duration,default=0)>=7000000 and not proc.stderr.strip()
        return ok, "decoded_8s" if ok else "decode_failed",round(time.monotonic()-start,1)
    except subprocess.TimeoutExpired:
        return False,"timeout",round(time.monotonic()-start,1)
    except Exception:
        return False,"probe_error",round(time.monotonic()-start,1)
entries=[(lines[i].rsplit(",",1)[-1],lines[i+1]) for i in range(len(lines)-1) if lines[i].startswith("#EXTINF")]
def check(e):
    name,url=e
    ok,reason,elapsed=probe(url)
    return {"name":name,"reachable":ok,"decoded":ok,"reason":reason,"elapsed_seconds":elapsed,"changed":False}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(check,entries))
report={"checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"test":"ffmpeg_decode_8s","channels":results}
Path("status.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))

history_path=Path("history.json")
history=json.loads(history_path.read_text()) if history_path.exists() else []
cutoff=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(hours=72)
history=[x for x in history if datetime.datetime.fromisoformat(x["checked_at"])>=cutoff]
history.append(report)
history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2))
