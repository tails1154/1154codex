#!/usr/bin/env python3
import html
import secrets
import time
from pathlib import Path
from urllib.parse import parse_qs
from common import body, current_user, json_out, page, tiny_values
import fcntl
import json

DB = Path('/opt/tailsgaming/tinydb/1154codex_device_codes.json')
LOCK = Path(str(DB) + '.lock')
TTL = 15 * 60

def query(name):
    return parse_qs(__import__('os').environ.get('QUERY_STRING', '')).get(name, [''])[0]

def read_db():
    try:
        return json.loads(DB.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}

def write_db(data):
    DB.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(DB) + '.tmp')
    tmp.write_text(json.dumps(data), encoding='utf-8')
    tmp.replace(DB)

def mutate(fn):
    with LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        data = read_db()
        result = fn(data)
        write_db(data)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        return result

def new_code(data):
    now = int(time.time())
    for key in list(data):
        if data[key].get('expires_at', 0) < now:
            del data[key]
    device_id = secrets.token_urlsafe(32)
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    user_code = ''.join(secrets.choice(alphabet) for _ in range(4)) + '-' + ''.join(secrets.choice(alphabet) for _ in range(4))
    data[device_id] = {'user_code': user_code, 'created_at': now, 'expires_at': now + TTL, 'username': None}
    return device_id, user_code

def create():
    device_id, user_code = mutate(new_code)
    json_out({'device_auth_id': device_id, 'user_code': user_code, 'interval': '5', 'expires_in': TTL, 'verification_uri': 'https://tails1154.com:9782/cgi-bin/1154codex/device.py?user_code=' + user_code})

def approve(user_code):
    user = current_user()
    if not user:
        page('Device login', '<h1>Sign in required</h1><p>Sign in with your Tails1154 account before approving this device.</p><p><a href="/cgi-bin/1154codex/login.py">Log in</a></p>', '401 Unauthorized')
        return
    def mark(data):
        for record in data.values():
            if record.get('user_code') == user_code and record.get('expires_at', 0) >= int(time.time()):
                record['username'] = user
                return True
        return False
    if __import__('os').environ.get('REQUEST_METHOD', 'GET').upper() == 'POST':
        if mutate(mark):
            page('Device approved', '<h1>Device approved</h1><p>You can return to 1154codex now.</p>')
        else:
            page('Device login', '<h1>Code expired</h1><p>Request a new device code.</p>', '400 Bad Request')
    else:
        page('Approve device', f'<h1>Approve 1154codex</h1><p>Approve device code <b>{html.escape(user_code)}</b> for <b>{html.escape(user)}</b>?</p><form method="post"><button>Approve device</button></form>')

def poll():
    req = body()
    device_id = str(req.get('device_auth_id', ''))
    user_code = str(req.get('user_code', ''))
    def get(data):
        record = data.get(device_id)
        if not record or record.get('user_code') != user_code or record.get('expires_at', 0) < int(time.time()):
            return 'expired'
        return record.get('username') or 'pending'
    status = mutate(lambda data: get(data))
    if status == 'pending':
        json_out({'error': 'authorization_pending'}, 403)
    elif status == 'expired':
        json_out({'error': 'expired_token'}, 404)
    else:
        def consume(data):
            record = data.get(device_id, {})
            record['authorization_code'] = secrets.token_urlsafe(32)
            record['code_verifier'] = secrets.token_urlsafe(48)
            record['code_challenge'] = record['code_verifier']
            record['consumed'] = False
            data[device_id] = record
            return record
        record = mutate(consume)
        json_out({'authorization_code': record['authorization_code'], 'code_challenge': record['code_challenge'], 'code_verifier': record['code_verifier']})

action = query('action')
if action == 'create':
    create()
elif action == 'poll' or query('device_auth_id'):
    poll()
elif query('user_code'):
    approve(query('user_code'))
elif __import__('os').environ.get('REQUEST_METHOD', 'GET').upper() == 'POST':
    create()
else:
    page('Device login', '<h1>Approve 1154codex</h1><p>Enter the one-time code shown in your 1154codex terminal.</p><form method="get"><label>One-time code<input name="user_code" required autocomplete="one-time-code" placeholder="ABCD-EFGH"></label><button>Continue</button></form>')
