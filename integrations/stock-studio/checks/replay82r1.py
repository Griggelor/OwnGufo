"""Offline regression for exactly two G82 Qwen4 attempts, in capture order.

No arguments replays the sanitized fixture. Two log arguments also verify its
projection. Assumes genuine producer lines. This checks the old cutoff only,
not Windows sampling, process termination or the outcome of another run.
"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
import memory_watch

FIELD = ROOT / "lab87" / "field82r1.json"
STAMP = r"[0-9-]{10} [0-9:]{8} \[INFO\] "
PREFIX = "G82 event=memory unix_ms=# pid=# adapter_pid=# phase="
VALUES = " samples=@ ram_free_mib=@ commit_free_mib=@"
TAIL = " gpu_shared_mib=@ peak_since_ready_mib=@"

# # skips a counter, @ keeps one. No arbitrary text leaves the parser.
RULES = {
    "launch": "G82 event=launch profile=gufo-qwen4-q4 part=00001 quant=UD-Q4_K_XL load=unset lazy=unset",
    "guard": "G82 event=memory_guard ram_floor_mib=@ commit_floor_mib=@ shared_stop_mib=@",
    "loaded": STAMP + r"\[loader\] event=load_completed kind=text elapsed_ms=@ monotonic_us=# "
              "model=Qwen4-35B-A3B-Q4-GGUF sessions=1 context_tokens=262112 speculative=dflash2 "
              "draft_limit=7 disk_cache=off rss_mib=# host_available_mib=# gpu_device_used_mib=# gpu_device_total_mib=#",
    "listening": STAMP + r"\[server\] event=listening monotonic_us=# address=http://127\.0\.0\.1:# "
                 "max_connections=# max_body_bytes=#",
    "models_ok": STAMP + r"\[http\] request=r# event=completed method=GET path=/v1/models status=200 "
                 r"duration_ms=#\.# outcome=completed rss_mib=# host_available_mib=#",
    "ready": "G82 ready context=262112 session=1 vision=on draft=dflash2",
    "chat": PREFIX + "chat" + VALUES + " private_mib=# adapter_private_mib=# gpu_dedicated_mib=@" + TAIL,
    "forward": "G82 event=chat_forward unix_ms=#",
    "end": "G82 event=chat_end unix_ms=#",
    "stop_shared": "G82 event=memory_stop phase=chat reason=shared action=requested",
    "cutoff_sample": PREFIX + "chat" + VALUES +
                     " private_mib=unknown adapter_private_mib=unknown gpu_dedicated_mib=unknown" + TAIL,
    "summary": "G82 event=memory_summary unix_ms=# pid=# adapter_pid=# phase=chat samples=@ "
               "min_ram_free_mib=@ min_commit_free_mib=@ max_private_mib=# max_adapter_private_mib=# "
               "max_gpu_dedicated_mib=@ max_gpu_shared_mib=@ pal_override81=unset phase_overlaps=# peak_since_ready_mib=@",
    "guard_message": r"G82 Windows memory guard stopped this engine\. Gufo shared GPU memory reached the @ MiB stop threshold\.",
    "exited": r"\[studio\] attempt end reason=exited exit_code=2",
    "killed": r"\[studio\] attempt end reason=killed exit_code=1",
}
PATTERNS = {key: re.compile(rule.replace("#", "[0-9]{1,15}").replace("@", "([0-9]{1,15})"))
            for key, rule in RULES.items()}
COMMON = "launch guard loaded listening models_ok "
SEQUENCES = [
    (COMMON + "ready chat forward end chat forward chat chat stop_shared cutoff_sample summary guard_message exited").split(),
    (COMMON + "killed").split(),
]


def require(condition):
    if not condition:
        raise ValueError("Incomplete or inconsistent G82 field evidence")


def project(lines):
    rows = []
    for line in lines:
        line = line.rstrip("\r\n")
        if not line:
            continue
        require(not rows or rows[-1][0] not in ("exited", "killed"))
        for key, pattern in PATTERNS.items():
            if match := pattern.fullmatch(line):
                rows.append([key, *map(int, match.groups())])
                break
        else:
            require(rows and not re.search(
                r"event=(launch|memory_guard|memory_stop|memory_summary|load_completed|load_failed|listening|"
                r"chat_forward|chat_end)|G82 ready|Windows memory guard|\[studio\] attempt end|"
                r"event=memory .*phase=chat |event=completed .*path=/v1/models ", line))
        require(len(rows) <= len(SEQUENCES[0]))
    return rows


class Child:
    """No OS process. Count only the guard's requests."""
    requests = 0

    def poll(self):
        return None

    def kill(self):
        self.requests += 1


def replay(attempts):
    require(type(attempts) is list and len(attempts) == 2)
    for rows, expected in zip(attempts, SEQUENCES):
        require(type(rows) is list and len(rows) == len(expected))
        for row, name in zip(rows, expected):
            require(type(row) is list and len(row) == PATTERNS[name].groups + 1 and row[0] == name)
            require(all(type(n) is int and 0 <= n < 10**15 for n in row[1:]))
        require(rows[1][1:] == [8192, 8192, 4096] and rows[2][1] > 0)

    rows = attempts[0]
    _, count, ram, commit, shared, peak = rows[-4]
    _, total, min_ram, min_commit, max_device, maximum, reported = rows[-3]
    limit = rows[1][-1]
    require(rows[-2][1] == limit <= shared == peak == maximum == reported)
    require(total == count and ram >= min_ram >= 8192 and commit >= min_commit >= 8192)
    child = Child()
    events = []
    watch = memory_watch._Watch(child, events.append, guard=True)
    watch.phase("chat")
    previous = 0
    for name, *values in rows:
        if name == "chat":
            index, free, available, device, used, high = values
            require(previous < index < total and min_ram <= free and min_commit <= available)
            require(0 < device <= max_device and used == high < limit)
            watch.check((free, available, None, None, device, used))
            require(not watch.failed.is_set())
            previous = index
    watch.check((ram, commit, None, None, None, shared))
    require(child.requests == 1 and watch.stop_reason == "shared" and
            events == ["event=memory_stop phase=chat reason=shared action=requested"])
    return {"native_loads": 2, "models_ok": 2, "adapter_ready_records": 1,
            "shared_stop_mib": limit, "observed_shared_mib": shared,
            "first": "guard_shared_chat", "second": "killed_cause_unknown"}


def main(paths):
    try:
        require(len(paths) in (0, 2))
        attempts = json.loads(FIELD.read_text("ascii"))
        result = replay(attempts)
        for path, expected in zip(paths, attempts):
            with Path(path).open(encoding="ascii", errors="replace") as stream:
                require(project(stream) == expected)
    except (ValueError, OSError):
        print("G82 replay input unavailable or inconsistent.", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
