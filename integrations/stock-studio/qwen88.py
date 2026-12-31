"""G88 Qwen4 diagnostics. No remote endpoint, no model text or IDs in reports."""
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import model85
import pairs72
import probe70 as api
import qwen80
from smoke71 import Stop, image_url, unique, user

PROFILES = qwen80.PROFILES
QUOTE = "杭州"
TASKS = (
    ("inventory", "Im Lager sind 83 Hefte. Verkauft werden sieben Kartons mit je neun Heften. "
     "24 Hefte kommen dazu, fünf gehen kaputt. Antworte nur mit dem vollständigen Satz "
     "„Es bleiben N Hefte.“ Ersetze N durch die richtige Zahl.", "Es bleiben 39 Hefte."),
    ("umlaut", "Korrigiere ausschließlich die Umlaute und das scharfe S. Gib nur den Satz zurück. "
     "Zwoelf Gaense ueberqueren die Strasse.", "Zwölf Gänse überqueren die Straße."),
    ("prose", "Erkläre in drei kurzen deutschen Sätzen, wie Regen entsteht. "
     "Verwende die Wörter Wasser, Wolken und Regen.", None),
    ("quote", f"Gib diese Zeile buchstabengetreu ohne Zusätze wieder.\nDie Stadt heißt {QUOTE}.",
     f"Die Stadt heißt {QUOTE}."),
)
ARMS = ("greedy", "sample")
HAN = re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ee5f"
                 "\U0002f800-\U0002fa1f\U00030000-\U0003347f]")


def need(ok, code):
    if not ok:
        raise Stop(code)


def script(text, quote=False):
    need(type(text) is str and len(text) <= 65536, "text_shape")
    try:
        text.encode("utf-8", "strict")
    except UnicodeError:
        raise Stop("unicode_scalar") from None
    # Discount one exact requested quote only. Never erase a quote in other tasks.
    present = quote and QUOTE in text
    residual = text.replace(QUOTE, " " * len(QUOTE), 1) if present else text
    matches = list(HAN.finditer(residual))
    return dict(chars=len(text), han_total=len(HAN.findall(text)), quote=int(present),
                unrequested=len(matches), first=matches[0].start() if matches else None,
                replacement=text.count("\ufffd"),
                escaped=len(re.findall(r"\\u[0-9a-fA-F]{4}", text)))


def body(profile, messages, *, sampled=False, thinking=True, cache=False):
    need(profile in PROFILES, "profile")
    return json.dumps(dict(model=profile, stream=False, messages=messages, seed=88,
        temperature=0.6 if sampled else 0, top_p=0.95, top_k=20, min_p=0,
        presence_penalty=0, repeat_penalty=1, frequency_penalty=0,
        max_tokens=1024 if thinking else 64, reasoning_budget_tokens=512 if thinking else 0,
        reasoning_effort="high" if thinking else "none", chat_template_kwargs={"enable_thinking": thinking},
        cache_prompt=cache, cache_capture=False, cache_persist=False),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def language(profile, arm, task):
    return body(profile, [dict(role="system", content="Antworte auf Deutsch. Übernimm ausdrücklich "
                "verlangte Zitate im Original."), user(task[1])], sampled=arm == "sample")


def fixture():
    # The model alias is the only intentional per-profile request change.
    return hashlib.sha256(b"\n".join(language(PROFILES[0], a, t) for a in ARMS for t in TASKS)).hexdigest()


def integer(v, low, high):
    need(type(v) is int and low <= v <= high, "usage")
    return v


def sample(data, profile, context, task, *, allow_cache=False, language_mode=True):
    need(data.get("object") == "chat.completion" and data.get("model") == profile
         and data.get("cache_persist") is False and "error" not in data, "response")
    choices = data["choices"]
    need(type(choices) is list and len(choices) == 1, "choices")
    choice = choices[0]
    msg = choice["message"]
    need(choice["finish_reason"] in ("stop", "length") and choice["index"] == 0
         and msg["role"] == "assistant" and not any(k in msg for k in (
             "reasoning", "tool_calls", "function_call", "refusal")), "answer")
    visible, thought = msg["content"], msg.get("reasoning_content", "")
    label, _, answer = task
    fields = {k: script(v, label == "quote") for k, v in (("visible", visible), ("reasoning", thought))}
    usage = data["usage"]
    gufo = usage["gufo"]
    prompt = integer(usage["prompt_tokens"], 1, context)
    generated = integer(usage["completion_tokens"], 1, min(context-prompt, 1024 if language_mode else 64))
    integer(usage["total_tokens"], prompt+generated, prompt+generated)
    reason = integer(usage["completion_tokens_details"]["reasoning_tokens"], 0, generated)
    cached = integer(usage["cached_tokens"], 0, prompt if allow_cache else 0)
    integer(usage["prompt_tokens_details"]["cached_tokens"], cached, cached)
    integer(gufo["prefill_tokens"], prompt-cached, prompt-cached)
    need(gufo["cache_disk_hit"] is False and gufo["cache_hit"] is bool(cached), "cache")
    proposed = integer(usage["draft_tokens"], 0, generated * 256)
    accepted = integer(usage["draft_tokens_accepted"], 0, min(generated, proposed))
    rounds = integer(gufo["draft_rounds"], 0, proposed)
    need(bool(proposed) == bool(rounds), "draft")
    for key in ("ttft_ms", "decode_ms", "prefill_ms"):
        v = gufo[key]
        need(type(v) in (float, int) and math.isfinite(v) and 0 <= v < 1000000, "time")
        fields[key] = v
    exact = (visible.strip().casefold() == answer.casefold() if not language_mode else
             visible.strip() == answer) if answer else all(
                 word in visible.casefold() for word in ("wasser", "wolken", "regen"))
    return dict(task=label, finish=choice["finish_reason"], target_met=exact,
                prompt=prompt, generated=generated, cached=cached, reasoning_tokens=reason,
                reasoning_seen=bool(reason and thought.strip()), proposed=proposed, accepted=accepted,
                rounds=rounds, **fields)


def exercise(profile, post, rows):
    for arm in ARMS:
        for i, task in enumerate(TASKS):
            row = sample(post(language(profile, arm, task)), profile, 8192, task)
            rows.append(dict(row, arm=arm))
            if arm == "sample":
                need(row["prompt"] == rows[i]["prompt"], "prompt_changed")


def long_test(profile, post, count, run, reload_only=False):
    def send(task, payload, warm=False):
        row = sample(post(payload), profile, 131072, task, allow_cache=warm, language_mode=False)
        run["rows"].append(row)
        need(row["finish"] == "stop" and row["target_met"] and not row["reasoning_tokens"]
             and not row["reasoning"]["chars"], "long_quality")
        return row

    short = ("reload" if reload_only else "short",
             "Gib nur diesen Satz wieder.\nÜber dem See steht ein Regenbogen.",
             "Über dem See steht ein Regenbogen.")
    first = send(short, body(profile, [user(short[1])], thinking=False))
    need(first["proposed"] > 0, "short_path")
    if reload_only:
        return
    long73 = api.long73
    task = ("long", "", long73.KEYS[0][1])

    def build(rows, tags):
        return body(profile, [user(long73.register(rows, tags) + "\nGib ausschließlich die vier "
                    "sechsstelligen Zahlen des ALPHA-Siegels in der ursprünglichen Reihenfolge "
                    "mit Leerzeichen dazwischen aus.")], thinking=False)

    payload = long73.calibrate(count, run.setdefault("calibration", {}), payload=build, target=128000)
    row = send(task, payload)
    need(row["prompt"] == 128000 and row["proposed"] > 0, "long_path")
    messages = [user([dict(type="image_url", image_url={"url": image_url()}),
                      dict(type="text", text="Welche Farbe hat die linke Bildhälfte? Nur ein deutsches Wort.")])]
    send(("image", "", "rot"), body(profile, messages, thinking=False, cache=True), True)
    need(run["encoded_batches"] > 0, "vision")
    messages.extend([dict(role="assistant", content="rot"),
                     user("Welche Farbe hat die rechte Hälfte? Nur ein deutsches Wort.")])
    send(("followup", "", "blau"), body(profile, messages, thinking=False, cache=True), True)


class Evidence(qwen80.Evidence):
    """Reuse the budget probe's process, HIP, allocation and memory checks."""

    def __init__(self, report):
        super().__init__(report)
        self.finished = threading.Event()

    def observe(self, line):
        pairs = re.findall(r"(?:^\s*|\s)(\w+)=(\S*)", line)
        f = dict(pairs)
        event = f.get("event")
        identity = line.startswith("G88 engine=")
        if identity or event in ("engine_contract", "qwen_budget82", "configured", "qwen_dflash82",
                                 "qwen_vision82", "adapter_input", "chat_options"):
            need(len(f) == len(pairs) and "[ERROR]" not in line, "duplicate")
        if identity:
            need(not event and "identity" not in self.seen and f.get("engine") == api.config.NATIVE88
                 and f.get("profile") == self.report["profile"]
                 and f.get("sha256") == self.report["engine"][:16]
                 and f.get("draft") == self.report["draft"] + "," and f.get("vision") == "on,"
                 and f.get("context") == str(self.report["context"]), "identity")
            self.seen.add("identity")
            return
        if event == "engine_contract":
            need(line.startswith("G88 ") and "engine_contract" not in self.seen
                 and (f.get("context"), f.get("slots"), f.get("vision")) ==
                 (str(self.report["context"]), "1", "1"), "contract")
            self.seen.add(event)
            return
        super().observe(line)
        if event == "qwen_budget82":
            need("budget" not in self.seen and f.get("selected_mib") == "0"
                 and f.get("offline") == "0" and qwen80._number(f, "floor_mib") >= 8192, "budget")
            self.seen.add("budget")
        if event == "memory_plan":
            need("plan" not in self.seen and len(f) == len(pairs) and f.get("checkpoint_bytes") == "off"
                 and f.get("profile") == self.report["profile"] and f.get("slots") == "1"
                 and f.get("context") == str(self.report["context"]) and f.get("draft") == self.report["draft"]
                 and qwen80._number(f, "reserve_bytes") >= 8192*1048576, "plan")
            self.seen.add("plan")
        if event == "qwen_head85":
            need(len(f) == len(pairs) and f.get("target") == "bf16" and f.get("draft") == "q8_0"
                 and self.report["draft"] == "dflash2", "head")
            self.report["bf16_target_q8_draft"] = True
        if event == "configured" and f.get("schema") == "component-cache-v1":
            need("cache" not in self.seen and f.get("ram_cache") == "off"
                 and all(f.get(k) == "0" for k in ("capacity_bytes", "disk_capacity_bytes",
                                                    "disk_backing_bytes")), "cache")
            self.seen.add("cache")
        if event in ("backing_prepared", "backing_grown"):
            raise Stop("backing")
        if event == "qwen_dflash82":
            need(qwen80._number(f, "state_bytes") > 0 and qwen80._number(f, "heap_bytes") > 0,
                 "dflash")
            self.seen.add("dflash")
        if event == "qwen_vision82":
            need(qwen80._number(f, "images") > 0 and qwen80._number(f, "patches") > 0, "vision")
            self.report["encoded_batches"] += 1
        if event == "adapter_input" and f.get("route") == "v1_chat_completions":
            self.calls += 1
        if event == "chat_end":
            self.finished.set()
        if event == "chat_options":
            n = len(self.report["controls"])
            lang = self.report["context"] == 8192
            temp = "0.6" if lang and n >= len(TASKS) else "0"
            expected = {"temperature": temp, "top_k": "20", "top_p": "0.95", "min_p": "0",
                        "presence_penalty": "0", "frequency_penalty": "0", "repeat_penalty": "1",
                        "reasoning_budget_tokens": "512" if lang else "0"}
            need(all(f.get(k) == v + "@request" for k,v in expected.items()) and
                 f.get("enable_thinking") == str(int(lang)) and f.get("effort") ==
                 ("high" if lang else "none"), "controls")
            self.report["controls"].append("greedy" if temp == "0" else "sample")

    def checked(self, expected=None):
        self.verify()
        need({"budget", "cache", "plan"} <= self.seen and
             (self.report["profile"] != PROFILES[1] or self.report.get("bf16_target_q8_draft")) and
             (("dflash" in self.seen) == (self.report["draft"] == "dflash2")), "path")
        if expected is not None:
            need({"memory_summary", "field_stopped"} <= self.seen and
                 len(self.report["controls"]) == self.calls == expected, "lifecycle")
            if expected == 4:
                need(self.report["encoded_batches"] > 0, "vision")
            self.report.update(cache_off=True, field_stopped=True)


def session(report, reload_only=False):
    ev = Evidence(report)
    long = report["context"] == 131072

    def execute(proc, port, key):
        deadline = time.monotonic() + 390
        while time.monotonic() < deadline:
            need(not ev.error and proc.poll() is None, ev.error or "startup")
            try:
                if api.request(proc, port):
                    break
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(.25)
        else:
            raise Stop("load_timeout")
        ev.ready.wait(6)
        ev.checked()

        def request(payload, count_timeout=None):
            ev.checked()
            ev.finished.clear()
            data = api.request(proc, port, key, body=payload, count_timeout=count_timeout,
                               long_chat=long and count_timeout is None)
            if count_timeout is None:
                ev.finished.wait(6)
            ev.checked()
            need(count_timeout is not None or ev.finished.is_set(), "missing_chat_end")
            return data.get("input_tokens") if count_timeout is not None else data

        if long:
            long_test(report["profile"], request, request, report, reload_only)
        else:
            exercise(report["profile"], request, report["rows"])
        ev.checked()
        proc.stdin.write(b"field-stop\n")
        proc.stdin.close()
        need(proc.wait(timeout=20) == 0, "shutdown")

    return ev, execute


def run(argv, port, report, reload_only=False):
    key = secrets.token_urlsafe(32)
    ev, execute = session(report, reload_only)
    reader = None
    try:
        with api.child(argv, api.field_env(key), api.ADAPTER, capture=True) as proc:
            reader = threading.Thread(target=ev.pump, args=(proc.stdout,), daemon=True)
            reader.start()
            try:
                execute(proc, port, key)
            finally:
                proc.stdin.close()
    finally:
        if reader and reader.ident is not None:
            reader.join(4)
            need(not reader.is_alive(), "drain")
    ev.checked(1 if reload_only else 4 if report["context"] == 131072 else len(TASKS)*2)


def binding():
    label, digest = api.config.identity(api.config.engine_home(api.ADAPTER))
    pin = (api.ADAPTER/"runtime"/"hip71.sha256").read_text(encoding="ascii").strip()
    need(label == api.config.NATIVE88 and all(re.fullmatch("[a-f0-9]{64}", s)
                                             for s in (digest, pin)), "binding")
    return digest, pin


def launch(path, long, mtp=None):
    engine, hip = binding()
    first, profile = api.first_split(path)
    need(profile.name in PROFILES and (not long or profile.name == PROFILES[1]), "profile")
    need(not mtp or (profile.name == PROFILES[0] and not long), "draft")
    parts = api.resolve(str(first), mtp_model=mtp, studio=True)
    need(parts.mode == "dflash2" or (profile.name == PROFILES[0] and parts.mode == "mtp"), "draft")
    def stamps():
        second = parts.model.with_name(parts.profile.first.replace("-00001-", "-00002-"))
        return tuple(model85.stamp(p.stat()) for p in (parts.model, second, parts.draft, parts.mmproj))

    before = stamps()
    revision = model85.verify(parts)
    need(profile.name != PROFILES[1] or revision == model85.REVISIONS[1], "q8_revision")
    context = 131072 if long else 8192
    report = dict(generation=88, adapter_revision=api.config.ADAPTER_REVISION,
                  kind="long" if long else "language", context=context, revision=revision,
                  profile=profile.name, draft=parts.mode, engine=engine, hip_runtime_sha256=hip,
                  fixture=fixture() if not long else None, runs=[], verdict="incomplete",
                  approved=False)
    name = "Qwen4-G88-" + ("Lang-" if long else "Sprache-") + secrets.token_hex(8) + ".json"
    dest = api.ADAPTER / name
    dest.touch(exist_ok=False)
    print("Bericht", name, flush=True)

    def verify():
        current = api.resolve(str(first), mtp_model=mtp, studio=True)
        need(current == parts and stamps() == before and
             binding() == (engine, hip), "changed")

    try:
        for index in range(2 if long else 1):
            verify()
            with socket.socket() as sock:
                sock.bind((api.HOST, 0))
                port = sock.getsockname()[1]
            argv = [api.ADAPTER/"llama-server.exe", "-m", first, "--port", str(port),
                    "-c", str(context), "--parallel", "1", "--strict-vram",
                    "--cache-ram-mib", "0", "--reasoning", "off" if long else "on"]
            argv.extend(["--dflash-model" if parts.mode == "dflash2" else "--mtp-model",
                         parts.draft, "--mmproj", parts.mmproj])
            state = dict(profile=profile.name, draft=parts.mode, engine=engine, hip_runtime_sha256=hip,
                         context=context, controls=[], rows=[], encoded_batches=0)
            report["runs"].append(state)
            pairs72.replace_report(dest, report)
            print("Qwen4", profile.name, revision, parts.mode, "Kontext", context,
                  "Neustart" if index else "Start", flush=True)
            run(argv, port, state, bool(index))
            verify()
        if not long:
            report["signals"] = signals(report)
            print(json.dumps(report["signals"], ensure_ascii=True))
        report["verdict"] = "measured"
    except Stop as exc:
        report["verdict"] = "failed"
        report["reason"] = str(exc) if re.fullmatch("[a-z_]{1,48}", str(exc)) else "guard"
        raise
    finally:
        pairs72.replace_report(dest, report)
    print("Messung abgeschlossen. Keine Hardwarefreigabe.", name)
    return 0


def signals(report):
    need(report["generation"] == 88 and report["adapter_revision"] == api.config.ADAPTER_REVISION
         and report["kind"] == "language" and report["profile"] in PROFILES
         and report["revision"] in model85.REVISIONS and report["context"] == 8192
         and report["fixture"] == fixture() and report["approved"] is False, "report")
    need(report["draft"] in ("mtp", "dflash2") and (report["profile"] == PROFILES[0] or
         (report["draft"] == "dflash2" and report["revision"] == model85.REVISIONS[1])), "revision")
    state, = report["runs"]
    need(all(state[k] == report[k] for k in ("engine", "hip_runtime_sha256", "profile", "draft", "context"))
         and all(re.fullmatch("[a-f0-9]{64}", report[k]) for k in ("engine", "hip_runtime_sha256"))
         and state["loaded_hip_sha256"] == report["hip_runtime_sha256"]
         and state["field_stopped"] is True and state["cache_off"] is True, "evidence")
    rows = state["rows"]
    need(report["profile"] != PROFILES[1] or state.get("bf16_target_q8_draft") is True, "head")
    need(len(rows) == len(TASKS)*2 and state["controls"] == [a for a in ARMS for _ in TASKS], "order")
    out = {}
    for i, row in enumerate(rows):
        arm, label = ARMS[i//len(TASKS)], TASKS[i%len(TASKS)][0]
        need(row["task"] == label and row["arm"] == arm and row["finish"] in ("stop", "length")
             and type(row["target_met"]) is bool and type(row["reasoning_seen"]) is bool
             and row["cached"] == 0 and row["prompt"] == rows[i%len(TASKS)]["prompt"], "order")
        prompt = integer(row["prompt"], 1, 8191)
        n = integer(row["generated"], 1, min(1024, 8192-prompt))
        integer(row["reasoning_tokens"], 0, n)
        integer(row["proposed"], 0, n*256)
        integer(row["accepted"], 0, min(n, row["proposed"]))
        for channel in ("visible", "reasoning"):
            d = row[channel]
            size = integer(d["chars"], 0, 65536)
            han = integer(d["han_total"], 0, size)
            quote = integer(d["quote"], 0, int(label == "quote"))
            integer(d["replacement"], 0, size)
            integer(d["escaped"], 0, size//6)
            need(integer(d["unrequested"], 0, han) == han - quote*len(QUOTE), "quote")
            if d["unrequested"]:
                integer(d["first"], 0, size-1)
            else:
                need(d["first"] is None, "script")
        counts = out.setdefault(arm, dict(visible_han=0, reasoning_han=0, unicode_flags=0, target_misses=0,
                                         truncated=0, reasoning_unverified=0, draft_requests=0))
        for channel in ("visible", "reasoning"):
            counts[channel+"_han"] += row[channel]["unrequested"]
            counts["unicode_flags"] += row[channel]["replacement"] + row[channel]["escaped"]
        counts["truncated"] += int(row["finish"] == "length")
        counts["target_misses"] += int(not row["target_met"])
        counts["reasoning_unverified"] += int(not row["reasoning_seen"])
        counts["draft_requests"] += int(row["proposed"] > 0)
    return out


def compare(left, right):
    reports = []
    for path in (left, right):
        with Path(path).open("rb") as f:
            raw = f.read(262145)
        need(len(raw) <= 262144, "size")
        report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        need(report["verdict"] == "measured" and signals(report) == report["signals"], "report")
        reports.append(report)
    a, b = reports
    need(all(a[k] == b[k] for k in ("engine", "hip_runtime_sha256", "fixture")), "pair")
    changed = [k for k in ("profile", "revision", "draft") if a[k] != b[k]]
    differences = []
    for x, y in zip(a["runs"][0]["rows"], b["runs"][0]["rows"], strict=True):
        need(x["prompt"] == y["prompt"], "pair_input")
        fields = [k for k in ("visible", "reasoning", "target_met", "finish", "reasoning_seen")
                  if x[k] != y[k]]
        if fields:
            differences.append(dict(arm=x["arm"], task=x["task"], fields=fields))
    return dict(approved=False, changed=changed, single_config_change=len(changed) == 1,
                left=signals(a), right=signals(b), differences=differences)


def main(args):
    if args == ["--check-install"]:
        need(len(fixture()) == 64 and script(QUOTE+"字", True)["unrequested"] == 1
             and script("\U00020000")["first"] == 0 and len(image_url()) > 100, "self_check")
        print("G88 qwen88 OK")
        return 0
    if len(args) == 3 and args[0] == "--compare":
        print(json.dumps(compare(*args[1:]), ensure_ascii=True, indent=2))
        return 0
    long = args[:1] == ["--long"]
    if long:
        args = args[1:]
    mtp = None
    if len(args) == 4 and args[2] == "--mtp-model" and not long:
        mtp = args[3]
        args = args[:2]
        need(bool(mtp), "arguments")
    need(not args or (len(args) == 2 and args[0] == "--model"), "arguments")
    need(os.name == "nt" and (api.ADAPTER/"llama-server.exe").is_file(), "windows_install")
    if args:
        path = args[1]
    else:
        test = ("Q8 Dynamic 3.5 bei 131072 mit Langtext, Bild und Neustart" if long
                else "Q4 oder Q8 mit acht Sprachproben bei 8192")
        if input(test + " nach SHA-256-Prüfung starten? [ja/Nein] ").strip().casefold() != "ja":
            return 0
        path = api.select_model(qwen=True)
    return launch(path, long, mtp) if path else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as exc:
        print("G88 Qwen4 gestoppt.", str(exc) if re.fullmatch("[a-z_]{1,48}", str(exc)) else "guard")
        sys.exit(2)
    except (OSError, EOFError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError,
            RecursionError, OverflowError, http.client.HTTPException, subprocess.SubprocessError):
        print("G88 Qwen4 gestoppt. Eingabe, Modellrevision und Installation prüfen.")
        sys.exit(2)
