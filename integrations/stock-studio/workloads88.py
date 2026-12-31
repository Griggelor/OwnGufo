"""Synthetic, local-only task mix for the Studio and Lemonade APIs. No model output is executed."""
from hashlib import sha256
import http.client
import json
from pathlib import Path
import re
import secrets
import sys
import time

import compare87 as api
import pairs72
import probe70
from smoke71 import Stop, unique

# Strict tasks deliberately mix copied spans and genuinely new fields. They test
# instruction following on a small fixture, not general language quality.
ROWS = tuple((f"Kiste {i:02}", (17*i+9)%97, (11*i+5)%71) for i in range(1,33))
BLOCK = "\n".join(f"{key} enthält {n} blaue und {m} grüne Kugeln." for key,n,m in ROWS)
CODE = "\n".join(f"bestand[{i}] = {n} + {m}" for i,(_,n,m) in enumerate(ROWS,1))
TEXT = "\n".join(f"{key} enthält insgesamt {n+m} Kugeln." for key,n,m in ROWS)
COUNTS = [n+m for _,n,m in ROWS]
CASES = {
    "copy": ("Gib alle folgenden Zeilen unverändert und ohne weitere Zeichen aus.\n"+BLOCK, BLOCK),
    "json": ("Antworte nur mit einem JSON-Objekt. Der einzige Schlüssel ist \"summen\". "
             "Sein Wert ist die Liste der 32 Summen aus Blau und Grün in der gegebenen Reihenfolge.\n"+BLOCK,
             {"summen":COUNTS}),
    "code": ("Erzeuge reinen Python-Quelltext, ohne Codeblock. Für jede Zeile genau eine Zuweisung "
             "nach dem Muster bestand[1] = 26 + 16 mit Index ab 1, Blau links, Grün rechts. "
             "Lass die Summen unausgerechnet. Keine weiteren Zeilen.\n"+BLOCK, CODE),
    "german": ("Formuliere pro Kiste genau einen deutschen Satz nach dem Muster "
               "„Kiste 01 enthält insgesamt 42 Kugeln.“. Addiere jeweils beide Farben. "
               "Behalte die zweistelligen Nummern. Keine weiteren Sätze.\n"+BLOCK, TEXT),
}


def fixture(name, model):
    d=json.loads(probe70.studio_payload())
    d.update(model=model,messages=[dict(role="user",content=CASES[name][0])],max_tokens=4096)
    return json.dumps(d,ensure_ascii=False,separators=(",",":")).encode()


def verify(name,text):
    if not isinstance(text,str):
        return False
    expected=CASES[name][1]
    if name=="json":
        try:
            v=json.loads(text,object_pairs_hook=unique)
            return v==expected and all(type(x) is int for x in v["summen"])
        except (Stop,ValueError,TypeError,RecursionError):
            return False
    # Compare as text, never import or evaluate a reply.
    lines=text.strip().replace("\r\n","\n").split("\n")
    if name=="code":
        return len(lines)==32 and all(re.fullmatch(
            rf"bestand\[{i}\] *= *{n} *\+ *{m}", line)
            for i,(line,(_,n,m)) in enumerate(zip(lines,ROWS),1))
    return lines==expected.split("\n")


def measure(name,port,prefix,model):
    api.endpoint(port,prefix,model)
    data,elapsed=api.post(port,prefix,fixture(name,model),240)
    api.require("error" not in data and data.get("model",model)==model,"model_or_error")
    answer,=data["choices"]
    msg=answer["message"]
    api.require(answer["finish_reason"]=="stop" and msg.get("role")=="assistant"
                and not msg.get("tool_calls") and not msg.get("function_call"),"finish")
    verified=verify(name,msg.get("content"))
    usage=data["usage"]
    prompt=api.integer(usage["prompt_tokens"],1,131072)
    completion=api.integer(usage["completion_tokens"],1,4096)
    api.require(api.integer(usage["total_tokens"])==prompt+completion,"usage")
    stats=usage.get("gufo",{})
    out=dict(task=name,verified=verified,input_tokens=prompt,output_tokens=completion,
             client_ms=api.millis(elapsed),model_echoed="model" in data,
             workload=sha256(fixture(name,"fixture")).hexdigest())
    details=usage.get("prompt_tokens_details",{})
    cached={api.integer(s["cached_tokens"],0,prompt) for s in (usage,details) if "cached_tokens" in s}
    api.require(len(cached)<=1,"cache")
    out["cached_tokens"]=next(iter(cached),None)
    if "prefill_tokens" in stats:
        new=api.integer(stats["prefill_tokens"],0,prompt)
        api.require(not cached or new+out["cached_tokens"]==prompt,"prefill")
        out["prefill_tokens"]=new
    for phase in ("ttft","prefill","decode"):
        key=phase+"_ms"
        if key in stats:
            if phase=="prefill" and out.get("prefill_tokens")==0 and stats[key]==0:
                continue
            out[key]=api.millis(stats[key])
            api.require(out[key]<=elapsed+.051,"clock")
    if "decode_ms" in out:
        out["decode_tps"]=round(completion*1000/out["decode_ms"],2)
    if "draft_tokens" in usage and "draft_tokens_accepted" in usage:
        out["proposed"]=api.integer(usage["draft_tokens"])
        out["accepted"]=api.integer(usage["draft_tokens_accepted"],0,min(completion,out["proposed"]))
    if "draft_rounds" in stats:
        out["rounds"]=api.integer(stats["draft_rounds"],0,out.get("proposed",1_000_000))
    return out


def run(root,port,prefix,model):
    api.endpoint(port,prefix,model)
    report=dict(schema="nano-workloads-88",runs=[],status="incomplete",comparable=False,
                binary_and_weights_verified=False,started_ms=time.time_ns()//1000000)
    path=Path(root)/("Nano-G88-Aufgaben-"+secrets.token_hex(6)+".json")
    path.touch(exist_ok=False)
    pairs72.replace_report(path,report)
    print("Bericht",path.name,flush=True)
    for name in CASES:
        r=measure(name,port,prefix,model)
        report["runs"].append(r)
        print(name, "korrekt" if r["verified"] else "abweichend",r["client_ms"], "ms",flush=True)
        pairs72.replace_report(path,report)
    report.update(status="verified" if all(r["verified"] for r in report["runs"]) else "quality_failed")
    pairs72.replace_report(path,report)
    return 0 if report["status"]=="verified" else 2


def main(args):
    if args==["--check-install"]:
        api.require(len(CASES)==4 and all(verify(k,v if type(v) is str else json.dumps(v))
                                       for k,(_,v) in CASES.items()),"fixture")
        print("G88 tasks OK")
        return 0
    api.require(not args,"arguments")
    print("Vier synthetische Anfragen an ein bereits lokal geladenes Nano. Keine Aktion mit Modellantworten.")
    port=int(input("Lokaler Port: "))
    prefix=input("API-Pfad /v1 oder /api/v1 [/v1]: ").strip() or "/v1"
    model=input("Exakte lokale Nano-Modell-ID: ").strip()
    api.endpoint(port,prefix,model)
    if input("Test starten? [ja/Nein] ").strip().lower()!="ja":
        return 0
    return run(probe70.ADAPTER,port,prefix,model)


if __name__=="__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Stop,ValueError,OSError,EOFError,KeyError,AttributeError,TypeError,ArithmeticError,
            RecursionError,IndexError,http.client.HTTPException):
        print("Abbruch. Lokalen Server und Antwortformat pruefen.")
        sys.exit(2)
