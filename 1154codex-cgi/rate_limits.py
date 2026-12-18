#!/usr/bin/env python3
"""Backend-client rate-limit and reset-credit compatibility endpoints."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from common import (available_reset_credits, body, consume_reset_credit,
                    current_user, json_out, usage)


def status_payload(user):
    stats = usage(user)
    now = datetime.now(timezone.utc)
    end = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    used_percent = int(stats.get('used_percent', 0))
    reset_seconds = max(0, int(end.timestamp() - now.timestamp()))
    return {
        'plan_type': 'plus',
        'rate_limit': {
            'allowed': bool(stats.get('allowed', True)),
            'limit_reached': not bool(stats.get('allowed', True)),
            'primary_window': {
                'used_percent': used_percent,
                'limit_window_seconds': 86400,
                'reset_after_seconds': reset_seconds,
                'reset_at': int(end.timestamp()),
            },
        },
        'rate_limit_reset_credits': {'available_count': available_reset_credits(user)},
        'account_id': user,
        'user_id': user,
    }


def credit_details(user):
    count = available_reset_credits(user)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return {
        'credits': [{
            'id': f'1154codex-reset-{user}',
            'reset_type': 'codex_rate_limits',
            'status': 'available',
            'granted_at': now.isoformat().replace('+00:00', 'Z'),
            'expires_at': None,
            'title': 'Tails1154 usage-limit reset',
            'description': 'Redeem to reset your current usage window.',
        } for _ in range(count)],
        'available_count': count,
        'total_earned_count': count,
    }


user = current_user()
if not user:
    json_out({'ok': False, 'error': 'login required'}, 401)
else:
    path = os.environ.get('PATH_INFO') or os.environ.get('SCRIPT_NAME', '')
    method = os.environ.get('REQUEST_METHOD', 'GET').upper()
    if path.endswith('/consume'):
        if method != 'POST':
            json_out({'ok': False, 'error': 'method not allowed'}, 405)
        elif consume_reset_credit(user):
            json_out({'code': 'reset', 'windows_reset': 1})
        else:
            json_out({'code': 'no_credit', 'windows_reset': 0})
    elif path.endswith('rate-limit-reset-credits'):
        json_out(credit_details(user))
    else:
        json_out(status_payload(user))
