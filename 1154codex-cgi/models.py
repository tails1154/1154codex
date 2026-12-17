#!/usr/bin/env python3
"""Authenticated model catalog for 1154codex."""
import json
from pathlib import Path
from common import current_user, json_out

if not current_user():
    json_out({'error': 'login required'}, 401)
else:
    try:
        catalog = json.loads(Path(__file__).with_name('models.json').read_text(encoding='utf-8'))
        json_out(catalog)
    except (OSError, ValueError):
        json_out({'models': []}, 502)
