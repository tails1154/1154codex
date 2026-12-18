#!/usr/bin/env python3
from datetime import datetime, timedelta, timezone
from common import current_user, json_out, usage

user = current_user()
if not user:
    json_out({'ok': False, 'error': 'login required', 'login': '/cgi-bin/1154codex/login.py', 'register': '/register.html'}, 401)
else:
    stats = usage(user)
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    limit = stats.get('limit')
    amount = lambda value: f'{int(value or 0)}.00'
    json_out({
        'ok': True,
        'user': user,
        'usage': stats,
        'reached': bool(limit is not None and stats.get('used', 0) >= limit),
        'usage_periods': [{
            'period': 'day',
            'period_start': int(start.timestamp()),
            'period_end': int(end.timestamp()),
            'resets_at': int(end.timestamp()),
            'current_usage_amount': {'amount': amount(stats.get('used', 0)), 'unit': 'usd'},
            'effective_usage_limit': None if limit is None else {
                'amount': amount(limit), 'unit': 'usd'
            },
        }],
    })
