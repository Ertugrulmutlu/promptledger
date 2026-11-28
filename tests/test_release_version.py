import subprocess
import sys

from promptledger import __version__
from promptledger.dashboard.server import create_handler


def test_release_version():
    result = subprocess.run([sys.executable, "-m", "promptledger.cli", "--version"], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == f"promptledger {__version__}"
    assert create_handler().server_version == f"PromptLedgerDashboard/{__version__}"
