#!/usr/bin/env python3
"""Authenticated OpenAI-compatible model discovery for 1154codex."""
import os
import requests
from common import current_user, json_out

if not current_user():
    json_out({'error': 'login required'}, 401)
else:
    url = os.environ.get('TAILS1154_CODEX_LLAMA_MODELS_URL', 'http://127.0.0.1:5933/v1/models')
    try:
        upstream = requests.get(url, timeout=15).json()
        data = upstream.get('data', [])
        models = [{'id': str(item.get('id', 'local-llama')), 'object': 'model', 'owned_by': 'tails1154'} for item in data]
        if not models:
            models = [{'id': os.environ.get('TAILS1154_CODEX_MODEL', 'local-llama'), 'object': 'model', 'owned_by': 'tails1154'}]
        json_out({'object': 'list', 'data': models, 'models': models})
    except (requests.RequestException, ValueError, AttributeError):
        json_out({'object': 'list', 'data': [{'id': 'local-llama', 'object': 'model', 'owned_by': 'tails1154'}], 'models': [{'id': 'local-llama', 'object': 'model', 'owned_by': 'tails1154'}]})
