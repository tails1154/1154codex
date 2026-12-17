#!/usr/bin/env python3
"""Small Responses-compatible adapter backed by the local llama-server."""
import json
import os
import time
import uuid
import requests
from common import body, current_user, json_out, usage

LLAMA_URL = os.environ.get('TAILS1154_CODEX_LLAMA_URL', 'http://127.0.0.1:5933/v1/chat/completions')
MODEL = os.environ.get('TAILS1154_CODEX_MODEL', 'local-llama')

def llama_model():
    if os.environ.get('TAILS1154_CODEX_MODEL'):
        return os.environ['TAILS1154_CODEX_MODEL']
    try:
        result = requests.get(LLAMA_URL.rsplit('/v1/', 1)[0] + '/v1/models', timeout=10).json()
        return str((result.get('data') or [{}])[0].get('id') or MODEL)
    except (requests.RequestException, ValueError, AttributeError, IndexError):
        return MODEL

def text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ''.join(text_of(item.get('text', '')) if isinstance(item, dict) else text_of(item) for item in value)
    if isinstance(value, dict):
        return text_of(value.get('text', ''))
    return ''

def messages_for(request):
    messages = []
    instructions = text_of(request.get('instructions', ''))
    if instructions:
        messages.append({'role': 'system', 'content': instructions})
    for item in request.get('input', []):
        if isinstance(item, dict) and (item.get('type') in ('message', 'input_text') or 'role' in item):
            role = item.get('role', 'user') if item.get('type') != 'input_text' else 'user'
            content = text_of(item.get('content', item.get('text', '')))
            if content:
                messages.append({'role': role, 'content': content})
        elif isinstance(item, str):
            messages.append({'role': 'user', 'content': item})
    return messages

def main():
    user = current_user()
    if not user:
        json_out({'error': {'message': 'login required', 'type': 'authentication_error'}}, 401)
        return
    request = body()
    messages = messages_for(request if isinstance(request, dict) else {})
    if not messages:
        json_out({'error': {'message': 'input is required', 'type': 'invalid_request_error'}}, 400)
        return
    quota = usage(user, consume=True)
    if not quota.get('allowed', True):
        json_out({'error': {'message': 'daily usage limit reached', 'type': 'rate_limit_error'}}, 429)
        return
    # TailsGPT is the public model name. The llama-server keeps its own local
    # model identifier and must never receive the UI alias.
    payload = {'model': llama_model(), 'messages': messages, 'stream': False}
    if 'temperature' in request:
        payload['temperature'] = request['temperature']
    try:
        upstream = requests.post(LLAMA_URL, json=payload, timeout=300)
        upstream.raise_for_status()
        result = upstream.json()
        content = ((result.get('choices') or [{}])[0].get('message') or {}).get('content', '')
    except (requests.RequestException, ValueError, KeyError):
        json_out({'error': {'message': 'local llama-server is unavailable', 'type': 'server_error'}}, 502)
        return
    now = int(time.time())
    response_id = 'resp_' + uuid.uuid4().hex
    response = {
        'id': response_id, 'object': 'response', 'created_at': now,
        'model': 'TailsGPT', 'status': 'completed',
        'output': [{'id': 'msg_' + uuid.uuid4().hex, 'type': 'message', 'role': 'assistant',
                    'status': 'completed', 'content': [{'type': 'output_text', 'text': content, 'annotations': []}]}],
        'output_text': content,
        'usage': result.get('usage', {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}),
    }
    if request.get('stream'):
        print('Content-Type: text/event-stream')
        print('Cache-Control: no-cache')
        print()
        for event, data in [('response.created', response), ('response.output_text.delta', {'delta': content}), ('response.completed', {'response': response})]:
            print(f'event: {event}\ndata: {json.dumps(data)}\n')
    else:
        json_out(response)

main()
