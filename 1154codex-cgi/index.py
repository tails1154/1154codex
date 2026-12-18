#!/usr/bin/env python3
import html
from common import current_user, page, usage

user = current_user()
if not user:
    page('1154codex', '<h1>Tails1154 1154codex</h1><p>Sign in with your Tails1154 account to use the local llama-server.</p><p><a href="/cgi-bin/1154codex/login.py">Log in</a></p><p><a class="secondary" href="/register.html">Need an account? Register here.</a></p>')
else:
    u = usage(user)
    admin = ' · <a href="/cgi-bin/1154codex/admin.py">Admin panel</a>' if user == 'tails1154' else ''
    page('1154codex', f'<h1>Tails1154 1154codex</h1><p>Signed in as <b>{html.escape(user)}</b>.</p><p>Model: <b>TailsGPT</b></p><p>Daily usage: <b>{u["used_percent"]}% used</b> ({u["remaining_percent"]}% remaining).</p><p><a href="/cgi-bin/1154codex/status.py">Status</a> · <a href="/cgi-bin/1154codex/usage.py">Usage JSON</a> · <a href="/cgi-bin/1154codex/api.py">API information</a>{admin}</p><p><a class="secondary" href="/cgi-bin/1154codex/logout.py">Log out</a></p>')
