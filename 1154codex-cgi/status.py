#!/usr/bin/env python3
import os
import requests
from common import current_user, json_out, usage

user = current_user()
if not user:
    json_out({'ok': False, 'error': 'login required'}, 401)
else:
    llama_url = os.environ.get('TAILS1154_CODEX_LLAMA_URL', 'http://127.0.0.1:5933/v1/chat/completions')
    try:
        health = requests.get(llama_url.rsplit('/v1/', 1)[0] + '/v1/models', timeout=5).ok
    except requests.RequestException:
        health = False
    json_out({'ok': True, 'service': 'Tails1154 1154codex', 'user': user,
              'model': 'TailsGPT', 'backend': 'local llama-server',
              'backend_online': health, 'usage': usage(user)})
