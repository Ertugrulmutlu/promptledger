import pytest
from promptledger.sdk import Integration, PluginManifest, PluginRegistry, PluginContext

class Example(Integration):
    manifest = PluginManifest('example', '1.0', ('healthcheck',))
    def run(self, capability, context, options):
        return dict(options)

class Entry:
    name = 'example'
    loaded = False
    def load(self):
        self.loaded = True
        return Example

def test_lazy_discovery():
    entry = Entry()
    registry = PluginRegistry([entry])
    assert registry.list() == [{'name':'example','status':'available'}]
    assert not entry.loaded

def test_run():
    assert PluginRegistry([Entry()]).run('example','healthcheck',PluginContext(None,True),{'ok':True}) == {'ok':True}

def test_confirmation():
    entry = Entry()
    with pytest.raises(ValueError,match='confirmation'):
        PluginRegistry([entry]).run('example','healthcheck',PluginContext(None),{})
    assert not entry.loaded

def test_duplicate():
    registry = PluginRegistry([Entry(),Entry()])
    assert registry.list()[0]['status']=='conflict'
    with pytest.raises(ValueError,match='ambiguous'):
        registry.load('example')

@pytest.mark.parametrize('manifest',[PluginManifest('BAD','1',('import',)),PluginManifest('ok','1',('unknown',)),PluginManifest('ok','1',('import',),2),PluginManifest('ok','1',('import','import'))])
def test_manifest(manifest):
    with pytest.raises(ValueError):
        manifest.validate()

def test_unsupported():
    with pytest.raises(ValueError,match='Unsupported'):
        PluginRegistry([Entry()]).run('example','publish',PluginContext(None,True),{})

def test_cli_list(capsys,monkeypatch):
    from promptledger.cli import main
    monkeypatch.setattr('promptledger.sdk.registry.metadata.entry_points',lambda **kw:[Entry()])
    assert main(['plugins','list']) == 0
    assert 'example' in capsys.readouterr().out
