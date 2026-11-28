"""Run from a fresh Python environment after installing release wheels."""
import os
import subprocess
import sys
import tempfile
from importlib import metadata, resources
from pathlib import Path

from promptledger import __version__
from promptledger.sdk import PluginRegistry

PROVIDERS = {"ollama", "promptfoo", "mlflow", "huggingface", "openai-compatible"}

def run(*args, cwd, env):
    return subprocess.check_output([sys.executable, "-m", "promptledger.cli", *args], cwd=cwd, env=env, text=True)

def main(mode):
    assert mode in {"core", "providers"}
    assert __version__ == metadata.version("promptledger") == "0.8.1"
    assert resources.files("promptledger.dashboard").joinpath("static", "index.html").is_file()
    registry = PluginRegistry()
    names = {p["name"] for p in registry.list()}
    assert names == (set() if mode == "core" else PROVIDERS), names
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, PROMPTLEDGER_HOME=str(Path(tmp)/"ledger"))
        env.pop("PYTHONPATH", None)
        assert run("--version", cwd=tmp, env=env).strip() == "promptledger 0.8.1"
        run("init", cwd=tmp, env=env)
        run("add", "--id", "release-smoke", "--text", "Say HELLO", cwd=tmp, env=env)
        assert "HELLO" in run("show", "--id", "release-smoke", cwd=tmp, env=env)
        for name in sorted(names):
            assert metadata.version(f"promptledger-{name}") == ("0.1.1" if name == "huggingface" else "0.1.0")
            run("plugins", "conformance", name, "--confirm", cwd=tmp, env=env)
    print(f"PASS: clean {mode} wheel smoke test")

if __name__ == "__main__":
    main(sys.argv[1])
