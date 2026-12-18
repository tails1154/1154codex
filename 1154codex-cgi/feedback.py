#!/usr/bin/env python3
"""Receive consented Codex feedback envelopes for the Tails1154 service."""
import hashlib
import json
import os
import time
from pathlib import Path

from common import json_out

STORE = Path('/home/tails1154/ecraft/1154codex_feedback')
MAX_BODY = 16 * 1024 * 1024

try:
    length = int(os.environ.get('CONTENT_LENGTH', '0') or 0)
except ValueError:
    length = 0

if os.environ.get('REQUEST_METHOD', 'POST').upper() != 'POST':
    json_out({'ok': True, 'service': 'Tails1154 feedback receiver'})
elif length <= 0 or length > MAX_BODY:
    json_out({'ok': False, 'error': 'invalid feedback payload size'}, 400)
else:
    payload = os.read(0, length)
    STORE.mkdir(parents=True, exist_ok=True)
    stamp = str(int(time.time()))
    digest = hashlib.sha256(payload).hexdigest()[:16]
    path = STORE / f'{stamp}-{digest}.envelope'
    path.write_bytes(payload)
    json_out({'ok': True, 'id': path.stem})
