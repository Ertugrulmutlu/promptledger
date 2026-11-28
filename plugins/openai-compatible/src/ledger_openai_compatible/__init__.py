"""Opt-in Chat Completions provider. No external runtime dependencies."""
import hashlib
import math
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

from promptledger.sdk import (TypedIntegration, PluginManifest, EvaluationProvider,
                              HealthcheckProvider, EvaluationResult)

# (base URL, credential environment variable, completion limit field)
PRESETS = {
    'openrouter': ('https://openrouter.ai/api/v1', 'OPENROUTER_API_KEY', 'max_completion_tokens'),
    'openai': ('https://api.openai.com/v1', 'OPENAI_API_KEY', 'max_completion_tokens'),
    'deepseek': ('https://api.deepseek.com', 'DEEPSEEK_API_KEY', 'max_tokens'),
    'groq': ('https://api.groq.com/openai/v1', 'GROQ_API_KEY', 'max_completion_tokens'),
    'lmstudio': ('http://127.0.0.1:1234/v1', 'LMSTUDIO_API_KEY', 'max_tokens'),
    'vllm': ('http://127.0.0.1:8000/v1', 'VLLM_API_KEY', 'max_tokens'),
}
_LOCAL = {'127.0.0.1', '::1'}
_MAX_RESPONSE = 8 * 1024 * 1024


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _configuration(options, *, evaluate=False):
    allowed = {'provider', 'base_url', 'allow_remote'}
    if evaluate:
        allowed |= {'model', 'expected', 'max_tokens', 'thinking'}
    if set(options) - allowed:
        raise ValueError('Unsupported options; API keys must be set in environment variables only')
    provider = options.get('provider', 'openrouter')
    if not isinstance(provider, str) or provider not in (*PRESETS, 'custom'):
        raise ValueError('Unknown provider preset')
    if provider == 'custom':
        base = options.get('base_url')
        env_name, limit_field = 'PROMPTLEDGER_API_KEY', 'max_tokens'
    else:
        if 'base_url' in options:
            raise ValueError('Preset endpoints cannot be overridden; use custom with its own API key')
        base, env_name, limit_field = PRESETS[provider]
    if not isinstance(base, str) or not base or len(base) > 1024 or re.search(r'[\s\\\x00-\x1f\x7f]', base):
        raise ValueError('Invalid API base URL')
    try:
        url = urlsplit(base)
        port = url.port
        if port is not None and not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError('Invalid API base URL') from None
    if (url.scheme not in ('http', 'https') or not url.hostname or url.username is not None
            or url.password is not None or '?' in base or '#' in base
            or not re.fullmatch(r'[A-Za-z0-9._~/-]*', url.path)
            or any(part in ('.', '..') for part in url.path.split('/'))
            or not re.fullmatch(r'[A-Za-z0-9.:-]+', url.hostname)):
        raise ValueError('Invalid API base URL; no embedded credentials, query, fragment or encoded path')
    local = url.hostname in _LOCAL
    if url.scheme != 'https' and not local:
        raise ValueError('HTTPS required except for literal loopback addresses')
    if not local and options.get('allow_remote') is not True:
        raise ValueError('Remote API requires allow_remote=true; prompt data may leave your computer and incur costs')
    key = os.environ.get(env_name, '').strip()
    if not key and not local:
        raise ValueError(f'Set {env_name} in your environment before calling the remote API')
    if key and (not key.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in key)):
        raise ValueError(f'Invalid credential in {env_name}')
    return provider, base.rstrip('/'), key, limit_field


def _request(base, key, path, payload=None):
    headers = {'Accept': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    request = Request(base + path, data=data, headers=headers)
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=120) as response:
            raw = response.read(_MAX_RESPONSE + 1)
    except HTTPError as exc:
        code = exc.code
        exc.close()
        hint = {400: 'Model or request settings rejected; check model ID, thinking and token limit', 401: 'API key missing or invalid', 403: 'Access denied; check model permissions', 402: 'Insufficient credits or billing restriction', 404: 'Model or endpoint not found', 429: 'Rate limit or provider capacity reached; try later or choose another model'}.get(code, 'Check endpoint and service availability')
        raise ValueError(f'API request failed (HTTP {code}): {hint}. No automatic retry.') from None
    except (URLError, OSError, ValueError):
        raise ValueError('API connection failed or timed out; check endpoint and service') from None
    if len(raw) > _MAX_RESPONSE:
        raise ValueError('API response exceeds size limit')
    try:
        obj = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ValueError('API returned invalid JSON') from None
    if not isinstance(obj, dict) or obj.get('error') is not None:
        raise ValueError('API returned an error or an invalid response')
    return obj


def _catalog_price(value):
    if type(value) not in (str, int, float):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and 0 <= number <= 1e6 else None


def _catalog_entry(provider, model):
    ident = model['id']
    name = model.get('name')
    entry = {'id': ident, 'name': name[:256] if isinstance(name, str) and name.strip() else ident,
             'pricing': 'unknown', 'batch': 'unknown', 'selectable': True}
    # Only OpenRouter documents USD per-token prices in this catalog format.
    if provider == 'openrouter':
        prices = model.get('pricing')
        if isinstance(prices, dict):
            inp, out = (_catalog_price(prices.get(k)) for k in ('prompt', 'completion'))
            req = _catalog_price(prices.get('request'))
            for k, v in [('input_per_million', inp), ('output_per_million', out)]:
                if v is not None:
                    entry[k] = v * 1_000_000
            if req is not None:
                entry['per_request'] = req
            if any(v is not None and v > 0 for v in (inp, out, req)):
                entry['pricing'] = 'paid'
            elif inp == out == 0 and req == 0:
                entry['pricing'] = 'free'
            elif inp == out == 0 and 'request' not in prices and (ident.endswith(':free') or ident == 'openrouter/free'):
                entry['pricing'] = 'free'
        endpoints = model.get('endpoints')
        if isinstance(endpoints, list) and endpoints and all(isinstance(e, str) for e in endpoints):
            batch = '/api/v1/batches' in endpoints
            chat = '/api/v1/chat/completions' in endpoints
            entry['batch'] = 'supported' if batch and chat else 'only' if batch else 'no'
            entry['selectable'] = chat
        if ident.endswith(':batch') or entry['name'].lower().endswith('(batch)'):
            entry['batch'] = 'only'
            entry['selectable'] = False
    return entry


class OpenAICompatiblePlugin(TypedIntegration, EvaluationProvider, HealthcheckProvider):
    manifest = PluginManifest('openai-compatible', '0.1.0', ('evaluate', 'healthcheck'))

    def healthcheck(self, options):
        provider, base, key, _ = _configuration(options)
        result = _request(base, key, '/models')
        models = result.get('data')
        if not isinstance(models, list):
            raise ValueError('Invalid model catalog response')
        return {'status': 'ok', 'provider': provider,
                'models': [m['id'] for m in models if isinstance(m, dict) and isinstance(m.get('id'), str)],
                'catalog': [_catalog_entry(provider, m) for m in models if isinstance(m, dict) and isinstance(m.get('id'), str) and 0 < len(m['id']) <= 256],
                'note': 'Model listing only; inference not tested'}

    def evaluate(self, request):
        if request.prompt.role == 'modelfile':
            raise ValueError('Test a prompt, not a Modelfile')
        from promptledger.core import contains_secret
        if contains_secret(request.prompt.content):
            raise ValueError('Possible secret detected; refusing to send prompt')
        options = request.options
        provider, base, key, limit_field = _configuration(options, evaluate=True)
        model, expected = options.get('model'), options.get('expected')
        if (not isinstance(model, str) or not model.strip() or len(model) > 256
                or not isinstance(expected, str) or not expected.strip()):
            raise ValueError('Nonempty model and expected text required')
        model = model.strip()
        limit = options.get('max_tokens', 1024)
        if type(limit) is not int or not 1 <= limit <= 32768:
            raise ValueError('max_tokens must be an integer from 1 to 32768')
        # Only the selected prompt is sent, not expected text or other workspace data.
        payload = {'model': model, 'messages': [{'role': 'user', 'content': request.prompt.content}],
                   'stream': False, limit_field: limit}
        thinking = options.get('thinking')
        if 'thinking' in options:
            if type(thinking) is not bool or provider not in ('deepseek', 'openrouter'):
                raise ValueError('thinking must be boolean and is supported for deepseek and openrouter only')
            if provider == 'deepseek':
                payload['thinking'] = {'type': 'enabled' if thinking else 'disabled'}
            else:
                payload['reasoning'] = {'enabled': thinking}
        started = time.monotonic()
        result = _request(base, key, '/chat/completions', payload)
        elapsed = (time.monotonic() - started) * 1000
        choices = result.get('choices')
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError('API returned no completion')
        choice = choices[0]
        if choice.get('finish_reason') != 'stop':
            raise ValueError('Completion did not finish normally; no evaluation recorded (API charges may still apply)')
        message = choice.get('message')
        if not isinstance(message, dict) or not isinstance(message.get('content'), str) or not message['content'].strip():
            raise ValueError('API returned no usable text completion')
        metrics = {'contains_expected': int(expected in message['content']), 'duration_ms': elapsed}
        usage = result.get('usage')
        if isinstance(usage, dict):
            for name in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
                value = usage.get(name)
                if type(value) is int and value >= 0:
                    metrics[name] = value
            cost = usage.get('cost')
            if provider == 'openrouter' and type(cost) in (float, int) and 0 <= cost < float('inf'):
                metrics['cost_usd'] = cost
        # Comparison identity includes protocol, endpoint and output budget; expected text stays local.
        protocol = {'adapter': 'openai-compatible-v1', 'provider': provider, 'endpoint': base,
                    'model': model, 'expected': expected, 'max_tokens': limit, 'role': 'user'}
        if 'thinking' in options:
            protocol['thinking'] = thinking
        digest = hashlib.sha256(json.dumps(protocol, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
        # Do not persist custom URLs (which may contain private path identifiers), keys or raw response.
        metadata = {'adapter': 'openai-compatible', 'provider': provider, 'max_tokens': limit,
                    'endpoint_sha256': hashlib.sha256(base.encode()).hexdigest(),
                    'check': 'case-sensitive substring', 'message_role': 'user'}
        if 'thinking' in options:
            metadata['thinking'] = thinking
        # Requested model is the identity; routed provider/model can differ and is not guaranteed stable.
        actual = result.get('model')
        if isinstance(actual, str) and re.fullmatch(r'[A-Za-z0-9._:/-]{1,256}', actual):
            metadata['actual_model'] = actual
        if provider == 'openrouter' and model in ('openrouter/free', 'openrouter/auto'):
            digest = None
            metadata['dynamic_routing'] = True
        return EvaluationResult('openai-compatible:' + provider, metrics, model, digest, metadata)
