#!/usr/bin/env python3
from common import current_user, json_out, usage
user = current_user()
if not user:
    json_out({'ok': False, 'error': 'login required', 'login': '/cgi-bin/1154codex/login.py', 'register': '/cgi-bin/1154codex/register.py'}, 401)
else:
    json_out({'ok': True, 'user': user, 'usage': usage(user)})
