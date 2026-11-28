"""Fail closed on unexpected package names, versions or local artifact files."""
import re
import sys
import tarfile
import zipfile
from pathlib import Path
from email.parser import BytesParser

EXPECTED = {"promptledger": "0.8.1", **{f"promptledger-{p}": ("0.1.1" if p == "huggingface" else "0.1.0") for p in ("ollama", "promptfoo", "mlflow", "huggingface", "openai-compatible")}}
STATIC = {"index.html", "styles.css", "app.js", "workspace.js", "p1.js"}

def check_names(names):
    for name in names:
        parts = name.split("/")
        assert not any(p in {".git", ".venv", "__pycache__", ".promptledger", ".promptledger_demo", ".pytest_cache"} for p in parts), name
        assert not any(p == ".env" or p.startswith(".env.") and p not in {".env.example", ".env.template"} for p in parts), name
        assert not re.search(r"\.(?:db|sqlite3?|pem|key|pyc)(?:$|-)", name, re.I), name

def main(root):
    found = set()
    for path in sorted(Path(root).iterdir()):
        if path.suffix == ".whl":
            with zipfile.ZipFile(path) as z:
                names = z.namelist(); check_names(names)
                meta = BytesParser().parsebytes(z.read(next(n for n in names if n.endswith(".dist-info/METADATA"))))
                assert any(n.endswith("/LICENSE") for n in names), path
                if meta["Name"] == "promptledger":
                    assert STATIC <= {n.rsplit("/", 1)[-1] for n in names if n.startswith("promptledger/dashboard/static/")}
                    assert not meta.get_all("Requires-Dist", []) or all("extra ==" in x for x in meta.get_all("Requires-Dist", [])), "Core has mandatory dependencies"
                else:
                    assert any(n.endswith(".dist-info/entry_points.txt") for n in names), path
                kind = "wheel"
        elif path.name.endswith(".tar.gz"):
            with tarfile.open(path) as t:
                names = t.getnames(); check_names(names)
                meta = BytesParser().parsebytes(t.extractfile(next(n for n in names if n.count("/") == 1 and n.endswith("/PKG-INFO"))).read())
                assert any(n.endswith("/LICENSE") for n in names), path
                kind = "sdist"
        else:
            continue
        assert EXPECTED.get(meta["Name"]) == meta["Version"], path
        key = (meta["Name"], kind)
        assert key not in found, path
        found.add(key)
        print(f"OK {path.name}")
    assert found == {(name, kind) for name in EXPECTED for kind in ("wheel", "sdist")}, found

if __name__ == "__main__":
    main(sys.argv[1])
