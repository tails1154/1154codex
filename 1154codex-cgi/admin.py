#!/usr/bin/env python3
import html
import json
from common import AUTH_DB, body, current_user, grant_reset_credit, page, reset_all_usage, reset_user_usage, set_usage_config, tiny_values, usage_config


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
            elif action == 'reset_user':
                target = str(request.get('username', '')).strip()
                if target not in tiny_values(AUTH_DB):
                    message = 'That username does not exist.'
                else:
                    reset_user_usage(target)
                    message = f'Reset the current usage window for {target}.'
            elif action == 'grant_user_reset':
                target = str(request.get('username', '')).strip()
                if target not in tiny_values(AUTH_DB):
                    message = 'That username does not exist.'
                else:
                    grant_reset_credit(target)
                    message = f'Granted one usage-limit reset to {target}.'
            elif action == 'grant_all_reset':
                grant_reset_credit('*')
                message = 'Granted one usage-limit reset to every account.'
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
<form method="post"><button name="action" value="reset_limits">Reset everyone’s usage limit window</button></form>
<hr>
<form method="post"><label>Username for reset credit<input name="username" required pattern="[A-Za-z0-9]{{3,20}}"></label><button name="action" value="grant_user_reset">Give this user a usage-limit reset</button> <button name="action" value="reset_user">Reset this user now</button></form>
<form method="post"><button name="action" value="grant_all_reset">Give everyone one usage-limit reset</button></form>''')
