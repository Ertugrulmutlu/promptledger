import json
from dataclasses import asdict, is_dataclass
from . import PluginContext, PluginRegistry, CAPABILITIES
from .state import PluginState

def registry_for(ledger):
    return PluginRegistry(state=PluginState(ledger.db_path.parent / 'plugins.json'))

def configure(subparsers):
    parser = subparsers.add_parser('plugins', help='Discover and run optional plugins')
    sub = parser.add_subparsers(dest='plugin_command', required=True)
    sub.add_parser('list')
    sub.add_parser('doctor', help='Inspect installed entry points without executing plugin code')
    for name in ('enable','disable'):
        cmd = sub.add_parser(name)
        cmd.add_argument('name')
    scaffold = sub.add_parser('scaffold', help='Create a standalone typed plugin project')
    scaffold.add_argument('name')
    scaffold.add_argument('--out', required=True)
    for name in ('info', 'validate', 'run', 'conformance'):
        cmd = sub.add_parser(name)
        cmd.add_argument('name')
        cmd.add_argument('--confirm', action='store_true', help='Allow trusted third-party Python code to execute')
        if name == 'run':
            cmd.add_argument('capability', choices=sorted(CAPABILITIES))
            cmd.add_argument('--options', default='{}', help='JSON object')
            cmd.add_argument('--options-file', help='Read JSON options from a file instead')

def execute(ledger, args):
    if args.plugin_command == 'scaffold':
        from .developer import scaffold
        print(scaffold(args.name, args.out))
        return 0
    registry = registry_for(ledger)
    if args.plugin_command == 'conformance':
        from .developer import conformance
        result = conformance(registry, args.name, args.confirm)
    elif args.plugin_command == 'list':
        result = registry.list()
    elif args.plugin_command == 'doctor':
        result = {'api_version': 1, 'plugins': registry.list(), 'note': 'Metadata only; use validate NAME --confirm to execute plugin validation.'}
    elif args.plugin_command in ('enable','disable'):
        ledger._ensure_initialized()
        registry.set_enabled(args.name, args.plugin_command=='enable')
        result = {'name': args.name, 'status': 'enabled' if args.plugin_command=='enable' else 'disabled'}
    else:
        context = PluginContext(ledger, args.confirm)
        context.require_confirmation()
        if args.plugin_command == 'run':
            from pathlib import Path
            options = json.loads(Path(args.options_file).read_text(encoding='utf-8-sig') if args.options_file else args.options)
            result = registry.run(args.name, args.capability, context, options)
        else:
            result = asdict(registry.load(args.name).manifest)
    if hasattr(result,'to_dict'): result=result.to_dict()
    elif is_dataclass(result): result=asdict(result)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
