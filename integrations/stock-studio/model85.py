"""Offline Unsloth Qwen4 revision check. Pins from Gufo models.lock.json at
4da5cd87 and d3442c37. Never run a model or hash it on the Studio launch path.
"""
from hashlib import sha256
import os
from pathlib import Path
import sys

from gufo_model import resolve
from smoke71 import Stop

REVISIONS = ("400b9113d44d", "b068eeccbecf")
FIRST = {
    "gufo-qwen4-q4": (
        (24719106144, "df7f699db92f4950ec820c89925eb40d912ea6a4c3f0388610b37ffe8a9421e6"),
        (25096552544, "a890a0e126b81d9718d67d35f848c6e92d63d25e34984d4d2d663cedb40fd9ce")),
    "gufo-qwen4-q8": (
        (40530169952, "30782cc438e6bf541166a1794252426276413fcb038ad1acd742ebc543011ee8"),
        (41651081312, "2a199b175fe27557ead317ce53982960ea8c9d507fa35cee965664155fe572de")),
}
SECOND = {
    "gufo-qwen4-q4": (11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"),
    "gufo-qwen4-q8": (21760487616, "537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e"),
}
EXTRA = {
    "dflash2": (240356608, "a03cca1d7211e663fd032689fe8c128c7d7e8cb47f19632747875fa75cee0cac"),
    "mtp": (2006805984, "09ee7bbed8eb6e8108c4d5eadbfb34f24e899a74ebae65a6675e7b0d660d7cf6"),
    "mmproj": (902822144, "db3ccef727493272bd338ca87a3e186caaf5fe442118de1c561f7e07ac15a70e"),
}


def stamp(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def verify(parts):
    name = parts.profile.name
    if name not in FIRST or parts.mode not in ("mtp", "dflash2") or not parts.mmproj:
        raise ValueError("Profil")
    second = parts.model.with_name(parts.profile.first.replace("-00001-", "-00002-"))
    paths = (parts.model, second, parts.draft, parts.mmproj)
    before = tuple(stamp(p.stat()) for p in paths)
    index, = [i for i, pin in enumerate(FIRST[name]) if pin[0] == before[0][2]]
    for path, state, pin, label in zip(paths, before, (
            FIRST[name][index], SECOND[name], EXTRA[parts.mode], EXTRA["mmproj"]),
            ("Teil 1", "Teil 2", parts.mode, "BF16-Projektor"), strict=True):
        print("Pruefe", label, flush=True)
        if state[2] != pin[0]:
            raise ValueError("Groesse")
        h = sha256()
        with path.open("rb") as f:
            # Compare handles to handles and paths to paths. Win32 CRT
            # device IDs can differ from the filesystem volume serial.
            opened = stamp(os.fstat(f.fileno()))
            if opened[2] != pin[0] or stamp(path.stat()) != state:
                raise ValueError("Geaendert")
            while chunk := f.read(4 << 20):
                h.update(chunk)
            if stamp(os.fstat(f.fileno())) != opened:
                raise ValueError("Geaendert")
        if h.hexdigest() != pin[1]:
            raise ValueError("SHA256")
    if before != tuple(stamp(p.stat()) for p in paths):
        raise ValueError("Geaendert")
    return REVISIONS[index]


def main():
    try:
        if len(sys.argv) > 2:
            return 2
        if len(sys.argv) == 1:
            if input("Qwen4 Q4/Q8 lokal mit SHA-256 pruefen? Liest alle Teile. [ja/Nein] ").strip().casefold() != "ja":
                print("Abgebrochen. Kein Modellstart.")
                return 0
            from probe70 import select_model
            path = select_model(qwen=True)
            if not path:
                print("Abgebrochen. Kein Modellstart.")
                return 0
        else:
            path = Path(sys.argv[1])
        parts = resolve(str(path), studio=True)
        revision = verify(parts)
        print("SHA-256 OK", parts.profile.quant, revision,
              "Dynamic 3.5" if revision == REVISIONS[1] else "aeltere Fassung")
        return 0
    except (Stop, OSError, EOFError, ValueError, RuntimeError, KeyboardInterrupt):
        print("Kein Nachweis. Teil 1 von UD-Q4_K_XL oder UD-Q8_K_XL, Teil 2, Drafter und BF16-Projektor pruefen.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
