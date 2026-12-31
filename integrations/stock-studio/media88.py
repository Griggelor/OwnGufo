"""Opt-in observation of exact image URI repetition within one chat POST."""
import re
from time import perf_counter_ns

KEYS = ("images", "repeats", "adjacent", "bytes", "repeat_bytes", "capped", "us")
LIMIT = 64
MARKER = re.compile("event=media_repeat88" + "".join(f" {k}=(0|[1-9][0-9]{{0,10}})" for k in KEYS))


def survey(payload):
    messages = payload.get("messages")
    if not isinstance(messages, list):
        return None
    start = perf_counter_ns()
    slots = {}
    seen = repeats = adjacent = volume = saved = capped = 0
    for message in messages:
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        previous = None
        for part in content:
            img = part.get("image_url") if isinstance(part, dict) and part.get("type") == "image_url" else None
            if isinstance(img, dict):
                img = img.get("url")
            # No URL access, no decoding and no content-derived identifier in logs.
            if isinstance(img, memoryview) and img.readonly and img.format == "B":
                inline = img[:11] == b"data:image/"
            elif isinstance(img, str):
                inline = img.startswith("data:image/") and img.isascii()
            else:
                inline = False
            if not inline:
                previous = None
                continue
            if seen == LIMIT:
                capped = 1
                break
            seen += 1
            volume += len(img)
            # Compare borrowed spans in place. Never convert the whole view or
            # retain it across calls. Bound candidates even on repetitive inputs.
            key = (len(img), type(img), img[-1])
            group = slots.setdefault(key, [])
            match = next((v for v in group if v == img), None)
            if match is None:
                previous = img
                group.append(img)
            else:
                repeats += 1
                saved += len(img)
                adjacent += int(previous is match)
                previous = match
        if capped:
            break
    if not seen:
        return None
    values = (seen,repeats,adjacent,volume,saved,capped,(perf_counter_ns()-start)//1000)
    return "event=media_repeat88"+"".join(f" {k}={v}" for k,v in zip(KEYS,values))


def record(stats,line):
    name = "event=media_repeat88"
    if name not in line:
        return
    prefix, _, tail=line.partition(name)
    m=MARKER.fullmatch(name+tail.rstrip("\r\n"))
    if not m or "event=" in prefix:
        stats["invalid"]=True
        return
    n,r,a,b,d,c,_=t=tuple(map(int,m.groups()))
    if not (a<=r<n<=LIMIT and (c==0 or c==1 and n==LIMIT)
            and b>=11*n and d>=11*r and b-d>=11*(n-r) and bool(r)==bool(d)):
        stats["invalid"]=True
        return
    stats["requests"]=stats.get("requests",0)+1
    for k,v in zip(KEYS,t):
        stats[k]=stats.get(k,0)+v
