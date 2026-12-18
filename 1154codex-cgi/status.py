#!/usr/bin/env python3
import os
from datetime import datetime, timedelta, timezone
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
    stats = usage(user)
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    limit = stats.get('limit')
    amount = lambda value: f'{int(value or 0)}.00'
    json_out({
        'ok': True, 'service': 'Tails1154 1154codex', 'user': user,
        'model': 'TailsGPT', 'backend': 'local llama-server',
        'backend_online': health, 'usage': stats,
        'reached': bool(limit is not None and stats.get('used', 0) >= limit),
        'usage_periods': [{
            # The current client parser requires the standard monthly label.
            # The actual timestamps remain the daily reset window used by the backend.
            'period': 'month',
            'period_start': int(start.timestamp()),
            'period_end': int(end.timestamp()),
            'resets_at': int(end.timestamp()),
            'current_usage_amount': {'amount': amount(stats.get('used', 0)), 'unit': 'usd'},
            'effective_usage_limit': None if limit is None else {
                'amount': amount(limit), 'unit': 'usd'
            },
        }],
    })
