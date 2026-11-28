import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Test optional providers directly from their package source, without fetching clients.
for provider in ('ollama','promptfoo','mlflow','huggingface','openai-compatible'):
    sys.path.insert(0,str(SRC.parent/'plugins'/provider/'src'))


import pytest

@pytest.fixture(autouse=True)
def isolate_promptledger_environment(monkeypatch):
    monkeypatch.delenv("PROMPTLEDGER_HOME", raising=False)
