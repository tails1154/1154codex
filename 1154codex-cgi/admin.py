#!/usr/bin/env python3
import html
import json
from common import body, current_user, page, reset_all_usage, set_usage_config, usage_config


def fail(message, status=403):
    page('1154codex admin', f'<h1>1154codex admin</h1><p>{html.escape(message)}</p>', status=status)


user = current_user()
if user != 'tails1154':
    fail('Admin access is restricted to the tails1154 account.')
else:
    request_method = __import__('os').environ.get('REQUEST_METHOD', 'GET').upper()
    message = ''
    if request_method == 'POST':
        request = body()
        action = str(request.get('action', '')).strip() if isinstance(request, dict) else ''
        try:
            if action == 'save':
                config = set_usage_config(str(request.get('mode', 'requests')), int(request.get('limit', '1000')))
                message = f"Saved {config['mode']} mode with a daily threshold of {config['limit']:,}."
            elif action in ('reset_usage', 'reset_limits'):
                reset_all_usage()
                message = 'Reset usage for every account.'
            else:
                message = 'Choose a valid admin action.'
        except (TypeError, ValueError):
            message = 'The threshold must be a positive whole number.'
    config = usage_config()
    selected_requests = ' selected' if config['mode'] == 'requests' else ''
    selected_tokens = ' selected' if config['mode'] == 'tokens' else ''
    page('1154codex admin', f'''<h1>1154codex admin</h1>
<p>Signed in as <strong>tails1154</strong>.</p>
<p style="color:#67e8aa">{html.escape(message)}</p>
<form method="post">
<label>Usage mode<select name="mode"><option value="requests"{selected_requests}>Request based</option><option value="tokens"{selected_tokens}>Token based</option></select></label>
<label>Daily threshold<input name="limit" type="number" min="1" step="1" value="{config['limit']}"></label>
<button name="action" value="save">Save usage settings</button>
</form>
<hr>
<form method="post"><button name="action" value="reset_usage">Reset everyone’s usage</button></form>
<form method="post"><button name="action" value="reset_limits">Reset everyone’s usage limit window</button></form>''')
