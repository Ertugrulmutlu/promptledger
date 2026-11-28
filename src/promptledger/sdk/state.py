"""Per-workspace explicit plugin preferences; no loading or network."""
import json
import os
import tempfile
from pathlib import Path

class PluginState:
    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError('Cannot read plugin preferences (plugins.json). Back up the file and repair it before running plugins.') from exc
        if not isinstance(data, dict) or any(not isinstance(k, str) or type(v) is not bool for k,v in data.items()):
            raise ValueError('Invalid plugin preferences file')
        return data

    def set(self, name, enabled):
        data = self.read()
        data[name] = enabled
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix='.plugins-', suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, sort_keys=True)
                f.write('\n')
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
