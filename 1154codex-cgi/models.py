#!/usr/bin/env python3
"""Authenticated OpenAI-compatible model discovery for 1154codex."""
import os
from common import current_user, json_out

if not current_user():
    json_out({'error': 'login required'}, 401)
else:
    model = {'id': 'TailsGPT', 'object': 'model', 'owned_by': 'tails1154'}
    json_out({'object': 'list', 'data': [model], 'models': [model]})
