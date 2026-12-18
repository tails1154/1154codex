#!/usr/bin/env python3
import os
import requests
from common import FREE_MODELS, body, canonical_model, catalog_models, current_user, json_out, usage

LLAMA_URL = os.environ.get('TAILS1154_CODEX_LLAMA_URL', 'http://127.0.0.1:5933/v1/chat/completions')
MODEL = os.environ.get('TAILS1154_CODEX_MODEL', 'local-llama')
MAX_INPUT = 24000

def llama_model():
    if os.environ.get('TAILS1154_CODEX_MODEL'):
        return os.environ['TAILS1154_CODEX_MODEL']
    try:
        result = requests.get(LLAMA_URL.rsplit('/v1/', 1)[0] + '/v1/models', timeout=10).json()
        return str((result.get('data') or [{}])[0].get('id') or MODEL)
    except (requests.RequestException, ValueError, AttributeError, IndexError):
        return MODEL

user = current_user()
if not user:
    json_out({'ok': False, 'error': 'login required', 'login': '/cgi-bin/1154codex/login.py', 'register': '/register.html'}, 401)
elif os.environ.get('REQUEST_METHOD', 'GET').upper() != 'POST':
    json_out({'ok': True, 'name': 'Tails1154 1154codex', 'backend': 'local llama-server', 'endpoint': '/cgi-bin/1154codex/api.py', 'usage': usage(user)})
else:
    request = body()
    prompt = str(request.get('prompt', '') or '').strip() if isinstance(request, dict) else ''
    messages = request.get('messages') if isinstance(request, dict) else None
    if not isinstance(messages, list):
        messages = [{'role': 'user', 'content': prompt}] if prompt else []
    clean, total = [], 0
    for item in messages:
        if isinstance(item, dict):
            content = str(item.get('content', ''))
            total += len(content)
            clean.append({'role': str(item.get('role', 'user')), 'content': content})
    if not clean:
        json_out({'ok': False, 'error': 'provide prompt or messages'}, 400)
    elif total > MAX_INPUT:
        json_out({'ok': False, 'error': f'input exceeds {MAX_INPUT} characters'}, 400)
    else:
        requested_model = str(request.get('model') or 'TailsGPT')
        backend_model = canonical_model(requested_model)
        if backend_model not in catalog_models() and requested_model not in catalog_models():
            json_out({'ok': False, 'error': f'model {requested_model!r} is not available'}, 400)
            raise SystemExit
        if backend_model in FREE_MODELS:
            current = usage(user)
            json_out({'ok': True, 'user': user, 'model': requested_model,
                       'backend_model': None, 'response': FREE_MODELS[backend_model],
                       'message': {'role': 'assistant', 'content': FREE_MODELS[backend_model]},
                       'usage': {'used': current.get('used', 0), 'limit': current.get('limit'), 'free': True},
                       'backend': 'static model'})
            raise SystemExit
        quota = usage(user)
        if not quota.get('allowed', True):
            json_out({'ok': False, 'error': 'daily usage limit reached', 'usage': quota}, 429)
        else:
            payload = {'model': llama_model(), 'messages': clean, 'stream': False, 'temperature': request.get('temperature', 0.7)}
            try:
                response = requests.post(LLAMA_URL, json=payload, timeout=300)
                response.raise_for_status()
                result = response.json()
                message = (result.get('choices') or [{}])[0].get('message') or {}
                llama_usage = result.get('usage') or {}
                charged = llama_usage.get('total_tokens') or 1
                quota = usage(user, consume=charged)
                json_out({'ok': True, 'user': user, 'model': requested_model, 'backend_model': result.get('model', payload['model']), 'response': message.get('content', ''), 'message': message, 'usage': quota, 'backend': 'local llama-server'})
            except (requests.RequestException, ValueError, KeyError):
                json_out({'ok': False, 'error': 'local llama-server is unavailable'}, 502)
