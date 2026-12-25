#!/usr/bin/env python3
"""مكتبة إنتاج محلية. لا تتصل بأي خدمة ولا تحفظ أي كلمة سر."""
import argparse, hashlib, json, os, shutil, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT=Path(os.environ.get("STUDIO_HOME", Path(__file__).parent/"data"))
TOOLS=json.loads((Path(__file__).parent/"tools.json").read_text(encoding="utf-8"))
STATE=ROOT/"state.json"
now=lambda: datetime.now(timezone.utc)
def load():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"clips":{},"log":[]}
def save(s):
    ROOT.mkdir(parents=True,exist_ok=True); t=STATE.with_suffix(".tmp")
    t.write_text(json.dumps(s,ensure_ascii=False,indent=1),encoding="utf-8"); t.replace(STATE)
def ff(*a): subprocess.run(["ffmpeg","-y","-loglevel","error",*map(str,a)],check=True)
def quota(s,name):
    """المتبقي وموعد التجدد. النافذة تبدأ مع أول توليد."""
    t=TOOLS[name]; start=None; used=0
    for e in s["log"]:
        if e.get("action")!="spend" or e["tool"]!=name: continue
        at=datetime.fromisoformat(e["at"])
        if start is None or (t["window_h"] and at>=start+timedelta(hours=t["window_h"])): start,used=at,0
        used+=e["cost"]
    reset=start+timedelta(hours=t["window_h"]) if start and t["window_h"] else None
    if reset and now()>=reset: used,reset=0,None
    return t["limit"]-used, reset
def usable(n): t=TOOLS[n]; return t["approved"] and t["auto"]
def log(s,action,**k): s["log"].append({"at":now().isoformat(timespec="seconds"),"action":action,**k})
def clip(s,c):
    if c not in s["clips"]: sys.exit("مقطع غير معروف: "+c)
    return s["clips"][c]
def plan(s,a):
    d=json.loads(Path(a.file).read_text(encoding="utf-8"))
    for i,shot in enumerate(d["shots"],1):
        cid=f'{d["episode"]}-{i:02d}'
        if cid in s["clips"]: continue
        s["clips"][cid]={"episode":d["episode"],"status":"pending",
          "prompt":"\n".join([d["character"],d["kit"],d["place"],shot]),"refs":d.get("refs",[])}
        print("أضيف",cid)
def nxt(s,a):
    todo=sorted(k for k,v in s["clips"].items() if v["status"]!="approved")
    if not todo: return print("كل المقاطع معتمدة")
    cid=todo[0]; c=s["clips"][cid]
    if c["status"]=="review": return print(cid,"ينتظر المراجعة: check ثم approve أو reject")
    free=[n for n in TOOLS if usable(n) and quota(s,n)[0]>=TOOLS[n]["cost"]]
    if not free:
        r=[quota(s,n)[1] for n in TOOLS if usable(n) and quota(s,n)[1]]
        return print("انتهى الحد. انتظر حتى", min(r).isoformat() if r else "موافقة على أداة أخرى")
    prev=[k for k,v in s["clips"].items() if v["episode"]==c["episode"] and k<cid and v.get("last")]
    print(f"المقطع: {cid}\nالأداة: {free[0]}\n--- البرومبت ---\n{c['prompt']}\nالمراجع: {c['refs']}")
    if prev: print("إطار البداية:",s["clips"][max(prev)]["last"])
def spend(s,a):
    clip(s,a.clip)
    if not usable(a.tool): sys.exit("أداة غير معتمدة أو كلفتها غير مؤكدة")
    cost=TOOLS[a.tool]["cost"]
    if quota(s,a.tool)[0]<cost: sys.exit("مرفوض: يتجاوز الحد")
    log(s,"spend",clip=a.clip,tool=a.tool,cost=cost); print("المتبقي:",quota(s,a.tool)[0])
def ingest(s,a):
    c=clip(s,a.clip)
    made=[e for e in s["log"] if e["action"]=="spend" and e["clip"]==a.clip]
    if not made: sys.exit("سجل الاستهلاك أولا: spend")
    d=ROOT/"clips"; d.mkdir(parents=True,exist_ok=True)
    n=sum(e["action"]=="ingest" and e["clip"]==a.clip for e in s["log"])+1
    dst=d/f"{a.clip}-v{n}.mp4"; shutil.copy(a.file,dst)
    last=d/f"{a.clip}-v{n}-last.png"; ff("-sseof","-0.2","-i",dst,"-update","1",last)
    c.update(status="review",file=str(dst),candidate_last=str(last)); c.pop("last",None)
    log(s,"ingest",clip=a.clip,tool=made[-1]["tool"],file=str(dst),sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    print("استلم",dst)
def check(s,a):
    c=clip(s,a.clip); out=ROOT/"clips"/f"{a.clip}-sheet.jpg"
    ff("-i",c["file"],"-vf","fps=1,scale=240:-2,tile=4x3","-frames:v","1",out); print(out)
def review(s,a):
    c=clip(s,a.clip)
    if c["status"]!="review": sys.exit("لا يوجد ملف للمراجعة")
    if a.cmd=="approve": c.update(status="approved",last=c["candidate_last"])
    else: c["status"]="pending"
    log(s,a.cmd,clip=a.clip); print(a.clip,a.cmd)
def ts(x): return f"0:{int(x//60):02d}:{x%60:05.2f}"
def assemble(s,a):
    cs=[v for k,v in sorted(s["clips"].items()) if v["episode"]==a.episode]
    if not cs or any(v["status"]!="approved" for v in cs): sys.exit("اعتمد كل المقاطع أولا")
    out=ROOT/"out"; out.mkdir(parents=True,exist_ok=True); parts=[]
    for i,c in enumerate(cs):
        p=out/f"_{i:02d}.mp4"; src=c["file"]
        has=subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=index","-of","csv=p=0",src],capture_output=True,text=True).stdout.strip()
        extra=[] if has else ["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        ff("-i",src,*extra,"-map","0:v:0","-map","0:a:0" if has else "1:a","-vf",
           "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,fps=24,format=yuv420p",
           "-c:v","libx264","-c:a","aac","-ar","48000","-ac","2","-shortest",p); parts.append(p)
    lst=out/"list.txt"; lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    joined=out/"_joined.mp4"; ff("-f","concat","-safe","0","-i",lst,"-c","copy",joined)
    ev=[f"Dialogue: 0,{ts(0)},{ts(3)},T,,0,0,0,,{a.title}"]
    # العداد: أوقات اللمسات التي عددتها أنت بعد المشاهدة
    T=[float(x) for x in a.touches.split(",") if x]
    for i,t in enumerate(T):
        ev.append(f"Dialogue: 0,{ts(t)},{ts(T[i+1] if i+1<len(T) else t+2)},C,,0,0,0,,{i+1}")
    ass=out/"titles.ass"
    ass.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,Bold,BorderStyle,Outline,Alignment,MarginL,MarginR,MarginV,Encoding
Style: T,Noto Naskh Arabic,54,&H00FFFFFF,&H00000000,1,1,3,8,30,30,90,1
Style: C,DejaVu Sans,120,&H0000FFFF,&H00000000,1,1,5,9,40,40,200,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""+"\n".join(ev),encoding="utf-8")
    final=(out/f"{a.episode}.mp4").resolve()
    music=["-stream_loop","-1","-i",str(Path(a.music).resolve())] if a.music else []
    amix=["-filter_complex","[1:a]volume=0.2[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]","-map","0:v","-map","[a]"] if a.music else []
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i","_joined.mp4",*music,*amix,"-vf","ass=titles.ass","-c:v","libx264","-crf","20","-c:a","aac",str(final)],cwd=out,check=True)
    mob=out/f"{a.episode}-mobile.mp4"; ff("-i",final,"-vf","scale=480:-2","-crf","28","-b:a","96k",mob)
    log(s,"assemble",episode=a.episode,file=str(final)); print(final,mob,sep="\n")
def status(s,a):
    for n in TOOLS:
        if usable(n): print(n,"متبقي",quota(s,n)[0])
    for k,v in sorted(s["clips"].items()): print(k,v["status"])
p=argparse.ArgumentParser(); sub=p.add_subparsers(dest="cmd",required=True)
for name,args in {"plan":["file"],"next":[],"spend":["clip","tool"],"ingest":["clip","file"],"check":["clip"],"approve":["clip"],"reject":["clip"],"assemble":["episode"],"status":[]}.items():
    q=sub.add_parser(name)
    for x in args: q.add_argument(x)
    if name=="assemble": q.add_argument("--title",default="الموهبة ياسين"); q.add_argument("--touches",default=""); q.add_argument("--music")
a=p.parse_args(); s=load()
{"plan":plan,"next":nxt,"spend":spend,"ingest":ingest,"check":check,"approve":review,"reject":review,"assemble":assemble,"status":status}[a.cmd](s,a)
save(s)
