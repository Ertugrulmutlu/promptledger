from promptledger.sdk import TypedIntegration, PluginManifest, HealthcheckProvider

class ExamplePlugin(TypedIntegration, HealthcheckProvider):
    manifest = PluginManifest('example', '0.1.0', ('healthcheck',))

    def healthcheck(self, options):
        return {'status': 'ok', 'message': options.get('message', 'Hello from a plugin')}
