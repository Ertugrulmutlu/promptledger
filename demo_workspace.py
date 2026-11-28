"""Create and launch an isolated disposable demo; never touch an existing workspace."""
import argparse
import tempfile
from pathlib import Path
from promptledger import PromptLedger
from promptledger.dashboard import launch_dashboard
from demo import _seed_data


def create_demo(home: Path) -> PromptLedger:
    ledger = PromptLedger(db_path=home / 'promptledger.db')
    if ledger.db_path.exists():
        raise FileExistsError('Refusing to overwrite an existing demo database.')
    ledger.init()
    _seed_data(ledger)
    for i, (content, score) in enumerate([('Respond with exactly HELLO.', 1), ('Respond with exactly GOODBYE.', 0)], 1):
        ledger.add('release-demo', content, reason='Illustrative demo version', collection='demo', role='user')
        ledger.record_evaluation('release-demo', i, 'demo-simulated', {'contains_expected': score}, model='simulated', dataset_hash='demo-expected-hello', metadata={'simulated': True})
    ledger.set_label('release-demo', 1, 'prod')
    ledger.set_label('release-demo', 2, 'staging')
    return ledger


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-open', action='store_true')
    args = parser.parse_args()
    home = Path(tempfile.mkdtemp(prefix='promptledger-demo-'))
    ledger = create_demo(home)
    print(f'Isolated demo: {home}', flush=True)
    print('Demo scores are simulated; no provider runs until explicitly requested.', flush=True)
    launch_dashboard(port=args.port, open_browser=not args.no_open, ledger=ledger)
