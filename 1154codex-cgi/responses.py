#!/usr/bin/env python3
"""Small Responses-compatible adapter backed by the local llama-server."""
import json
import os
import time
import uuid
import requests
from common import FREE_MODELS, body, catalog_models, current_user, json_out, usage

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

def reasoning_instruction(request):
    reasoning = request.get('reasoning', {})
    if isinstance(reasoning, dict):
        level = reasoning.get('effort') or reasoning.get('level') or 'medium'
    else:
        level = reasoning or 'medium'
    level = str(level).strip().lower()
    prompts = {
        'minimal': 'Use the shortest useful reasoning and answer directly.',
        'low': 'Use concise reasoning. Handle the request directly and avoid unnecessary detail.',
        'medium': 'Use balanced reasoning. Check the important details before answering.',
        'high': 'Use thorough reasoning. Check assumptions, edge cases, and the accuracy of the answer.',
        'ultra': 'Use deep, exhaustive reasoning. Work through constraints, alternatives, edge cases, and verify the final answer before responding.',
        'xhigh': 'Use deep, exhaustive reasoning. Work through constraints, alternatives, edge cases, and verify the final answer before responding.',
    }
    return level, prompts.get(level, prompts['medium'])

def messages_for(request):
    messages = []
    level, instruction = reasoning_instruction(request)
    messages.append({'role': 'system', 'content': f'TailsGPT reasoning level: {level}. {instruction}'})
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

def stream_llama_response(payload, requested_model, user):
    response_id = 'resp_' + uuid.uuid4().hex
    item_id = 'msg_' + uuid.uuid4().hex
    stream_payload = dict(payload, stream=True)
    upstream = requests.post(LLAMA_URL, json=stream_payload, timeout=300, stream=True)
    upstream.raise_for_status()
    print('Content-Type: text/event-stream')
    print('Cache-Control: no-cache')
    print()
    zero_usage = {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0,
                  'input_tokens_details': {'cached_tokens': 0},
                  'output_tokens_details': {'reasoning_tokens': 0}}
    response = {'id': response_id, 'object': 'response', 'created_at': int(time.time()),
                'model': requested_model, 'status': 'in_progress', 'output': [], 'usage': zero_usage}
    print('event: response.created\ndata: ' + json.dumps({'type': 'response.created', 'response': response}) + '\n')
    output_item = {'id': item_id, 'type': 'message', 'role': 'assistant',
                   'status': 'in_progress', 'content': []}
    print('event: response.output_item.added\ndata: ' + json.dumps(
        {'type': 'response.output_item.added', 'output_index': 0, 'item': output_item}) + '\n')
    print('event: response.content_part.added\ndata: ' + json.dumps(
        {'type': 'response.content_part.added', 'item_id': item_id, 'output_index': 0,
         'content_index': 0, 'part': {'type': 'output_text', 'text': '', 'annotations': []}}) + '\n')
    full_text = []
    full_reasoning = []
    final_usage = None
    for raw in upstream.iter_lines(decode_unicode=True):
        if not raw or not raw.startswith('data:'):
            continue
        data = raw[5:].strip()
        if data == '[DONE]':
            break
        try:
            chunk = json.loads(data)
        except ValueError:
            continue
        delta = ((chunk.get('choices') or [{}])[0].get('delta') or {})
        text = delta.get('content') or ''
        reasoning = delta.get('reasoning_content') or delta.get('reasoning') or ''
        if reasoning:
            full_reasoning.append(reasoning)
            event = {'type': 'response.reasoning_summary_text.delta', 'item_id': item_id,
                     'output_index': 0, 'summary_index': 0, 'delta': reasoning}
            print('event: response.reasoning_summary_text.delta\ndata: ' + json.dumps(event) + '\n')
        if text:
            full_text.append(text)
            event = {'type': 'response.output_text.delta', 'item_id': item_id,
                     'output_index': 0, 'content_index': 0, 'delta': text}
            print('event: response.output_text.delta\ndata: ' + json.dumps(event) + '\n')
        if chunk.get('usage'):
            final_usage = chunk['usage']
    content = ''.join(full_text)
    usage_data = final_usage or {}
    completed_usage = {
        'input_tokens': int(usage_data.get('prompt_tokens', 0) or 0),
        'output_tokens': int(usage_data.get('completion_tokens', 0) or 0),
        'total_tokens': int(usage_data.get('total_tokens', 0) or 0),
        'input_tokens_details': {'cached_tokens': 0},
        'output_tokens_details': {'reasoning_tokens': int(usage_data.get('reasoning_tokens', 0) or 0)},
    }
    quota = usage(user, consume=completed_usage['total_tokens'] or 1)
    final_item = dict(output_item, status='completed', content=[
        {'type': 'output_text', 'text': content, 'annotations': []}
    ])
    print('event: response.output_text.done\ndata: ' + json.dumps(
        {'type': 'response.output_text.done', 'item_id': item_id, 'output_index': 0,
         'content_index': 0, 'text': content}) + '\n')
    print('event: response.content_part.done\ndata: ' + json.dumps(
        {'type': 'response.content_part.done', 'item_id': item_id, 'output_index': 0,
         'content_index': 0, 'part': final_item['content'][0]}) + '\n')
    print('event: response.output_item.done\ndata: ' + json.dumps(
        {'type': 'response.output_item.done', 'output_index': 0, 'item': final_item}) + '\n')
    completed = dict(response, status='completed', output=[final_item], usage=completed_usage)
    print('event: response.completed\ndata: ' + json.dumps({'type': 'response.completed', 'response': completed}) + '\n')
    raise SystemExit

def static_response(requested_model, content, streamed):
    response_id = 'resp_' + uuid.uuid4().hex
    item_id = 'msg_' + uuid.uuid4().hex
    output_item = {'id': item_id, 'type': 'message', 'role': 'assistant',
                   'status': 'completed', 'content': [{'type': 'output_text', 'text': content, 'annotations': []}]}
    response = {'id': response_id, 'object': 'response', 'created_at': int(time.time()),
                'model': requested_model, 'status': 'completed', 'output': [output_item],
                'output_text': content,
                'usage': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0,
                          'input_tokens_details': {'cached_tokens': 0},
                          'output_tokens_details': {'reasoning_tokens': 0}}}
    if not streamed:
        json_out(response)
        return
    print('Content-Type: text/event-stream')
    print('Cache-Control: no-cache')
    print()
    for event in [
        {'type': 'response.created', 'response': dict(response, status='in_progress')},
        {'type': 'response.output_item.added', 'output_index': 0, 'item': output_item},
        {'type': 'response.output_text.delta', 'item_id': item_id, 'output_index': 0,
         'content_index': 0, 'delta': content},
        {'type': 'response.output_text.done', 'item_id': item_id, 'output_index': 0,
         'content_index': 0, 'text': content},
        {'type': 'response.output_item.done', 'output_index': 0, 'item': output_item},
        {'type': 'response.completed', 'response': response},
    ]:
        print(f"event: {event['type']}\ndata: {json.dumps(event)}\n")

def main():
    user = current_user()
    if not user:
        json_out({'error': {'message': 'login required', 'type': 'authentication_error'}}, 401)
        return
    request = body()
    try:
        with open('/home/tails1154/ecraft/1154codex_requests.log', 'a', encoding='utf-8') as log:
            log.write(json.dumps({'time': int(time.time()), 'path': os.environ.get('REQUEST_URI', ''),
                                  'keys': sorted(request) if isinstance(request, dict) else [],
                                  'stream': bool(request.get('stream')) if isinstance(request, dict) else False}) + '\n')
    except OSError:
        pass
    request = request if isinstance(request, dict) else {}
    requested_model = str(request.get('model') or 'TailsGPT')
    if requested_model not in catalog_models():
        json_out({'error': {'message': f'model {requested_model!r} is not available', 'type': 'invalid_request_error', 'code': 'model_not_found'}}, 400)
        return
    if requested_model in FREE_MODELS:
        static_response(requested_model, FREE_MODELS[requested_model], bool(request.get('stream')))
        return
    messages = messages_for(request)
    if not messages:
        json_out({'error': {'message': 'input is required', 'type': 'invalid_request_error'}}, 400)
        return
    quota = usage(user)
    if not quota.get('allowed', True):
        json_out({'error': {'message': 'daily usage limit reached', 'type': 'rate_limit_error'}}, 429)
        return
    # TailsGPT is the public model name. The llama-server keeps its own local
    # model identifier and must never receive the UI alias.
    payload = {'model': llama_model(), 'messages': messages, 'stream': False}
    if 'temperature' in request:
        payload['temperature'] = request['temperature']
    if request.get('stream'):
        try:
            stream_llama_response(payload, requested_model, user)
        except (requests.RequestException, ValueError):
            json_out({'error': {'message': 'local llama-server is unavailable', 'type': 'server_error'}}, 502)
        return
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
    output_item = {'id': 'msg_' + uuid.uuid4().hex, 'type': 'message', 'role': 'assistant',
                   'status': 'completed', 'content': [{'type': 'output_text', 'text': content, 'annotations': []}]}
    llama_usage = result.get('usage') or {}
    completion_details = llama_usage.get('completion_tokens_details') or {}
    reasoning_tokens = int(
        llama_usage.get('reasoning_tokens', completion_details.get('reasoning_tokens', 0)) or 0
    )
    response_usage = {
        'input_tokens': int(llama_usage.get('prompt_tokens', 0) or 0),
        'output_tokens': int(llama_usage.get('completion_tokens', 0) or 0),
        'total_tokens': int(llama_usage.get('total_tokens', 0) or 0),
        'input_tokens_details': {'cached_tokens': 0},
        'output_tokens_details': {'reasoning_tokens': reasoning_tokens},
    }
    quota = usage(user, consume=response_usage['total_tokens'] or 1)
    response = {
        'id': response_id, 'object': 'response', 'created_at': now,
        'model': requested_model, 'status': 'completed', 'output': [output_item],
        'output_text': content,
        'usage': response_usage,
    }
    if request.get('stream'):
        print('Content-Type: text/event-stream')
        print('Cache-Control: no-cache')
        print()
        created = dict(response)
        created['status'] = 'in_progress'
        part = output_item['content'][0]
        events = [
            {'type': 'response.created', 'response': created},
            {'type': 'response.output_item.added', 'output_index': 0, 'item': output_item},
            {'type': 'response.content_part.added', 'item_id': output_item['id'],
             'output_index': 0, 'content_index': 0, 'part': part},
            {'type': 'response.output_text.delta', 'item_id': output_item['id'],
             'output_index': 0, 'content_index': 0, 'delta': content},
            {'type': 'response.output_text.done', 'item_id': output_item['id'],
             'output_index': 0, 'content_index': 0, 'text': content},
            {'type': 'response.content_part.done', 'item_id': output_item['id'],
             'output_index': 0, 'content_index': 0, 'part': part},
            {'type': 'response.output_item.done', 'output_index': 0, 'item': output_item},
            {'type': 'response.completed', 'response': response},
        ]
        for event in events:
            name = event['type']
            print(f'event: {name}\ndata: {json.dumps(event)}\n')
    else:
        json_out(response)

main()
