"""Restore the complete set of pinned labs independent of individual retention."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

BASE = Path(__file__).resolve().parents[1]
REPO = "Griggelor/OwnGufo"
RUN = 52988460310
REV = "55d4ac3496c4ee8b4b645b1c2d5722d56ae7eec1"
ID = 18340026236
SHA = "cad3a6a0dd9648b4dc9609da3454c40a71361b03ad57d57071555c057e417e96"
LABS = (82, 83, 84, 85, 86, 88, 90, 92, 96)


def verify_source(run, artifact):
    if (run.get("id"), run.get("head_sha"), run.get("head_branch"), run.get("path"),
        run.get("conclusion"), run.get("repository", {}).get("full_name")) != (
            RUN, REV, "studio", ".github/workflows/studio-g87-reproduce.yml", "success", REPO):
        raise ValueError("unexpected lab preservation workflow")
    origin = artifact.get("workflow_run") or {}
    if (artifact.get("id"), artifact.get("name"), artifact.get("expired"),
        artifact.get("digest"), origin.get("id"), origin.get("head_sha")) != (
            ID, "G87-lab-inputs", False, "sha256:" + SHA, RUN, REV):
        raise ValueError("wrong or expired lab collection")


def members(data, pins):
    found = {}
    names = {f"lab{n}.zip" for n in LABS}
    with zipfile.ZipFile(data) as z:
        if len(z.infolist()) != len(names) or set(z.namelist()) != names:
            raise ValueError("unexpected lab set")
        for info in z.infolist():
            if not 0 < info.file_size < 16 << 20:
                raise ValueError("lab size")
            content = z.read(info)
            if hashlib.sha256(content).hexdigest() != pins[info.filename[:-4]+"_zip_sha256"]:
                raise ValueError("wrong " + info.filename)
            found[info.filename] = content
    return found


def restore(archive, dest, pins):
    import io
    content = archive.read_bytes()
    if hashlib.sha256(content).hexdigest() != SHA:
        raise ValueError("collection SHA-256")
    checked = members(io.BytesIO(content), pins)
    if any((dest / name).exists() for name in checked):
        raise ValueError("old laboratory files")
    created = []
    try:
        for name, payload in checked.items():
            path = dest / name
            with path.open("xb") as f:
                created.append(path)
                f.write(payload)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    print("Verified preserved lab set", len(checked), SHA)


def main():
    def gh(endpoint):
        return ["gh", "api", f"repos/{REPO}/actions/{endpoint}"]
    def get(endpoint):
        return json.loads(subprocess.check_output(gh(endpoint)))
    verify_source(get(f"runs/{RUN}"), get(f"artifacts/{ID}"))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "collection.zip"
        with path.open("xb") as f:
            subprocess.run(gh(f"artifacts/{ID}/zip"), stdout=f, check=True)
        restore(path, Path.cwd(), json.loads((BASE / "engine67.json").read_bytes()))


if __name__ == "__main__":
    main()
