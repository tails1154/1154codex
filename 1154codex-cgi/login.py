#!/usr/bin/env python3
import http.cookies
import os
import re
from common import AUTH_DB, SALT_DB, body, current_user, hash_password, page, tiny_values

def form(message=''):
    return f'<h1>Log in to 1154codex</h1><p>Use your Tails1154 account.</p><p style="color:#ff9b9b">{message}</p><form method="post"><label>Username<input name="username" required autocomplete="username"></label><label>Password<input name="password" type="password" required autocomplete="current-password"></label><button>Log in</button></form><p><a class="secondary" href="/cgi-bin/1154codex/register.py">Need an account? Register with Tails1154.</a></p>'

if current_user():
    page('1154codex', '<h1>Already logged in</h1><a href="/cgi-bin/1154codex/index.py">Continue</a>')
elif os.environ.get('REQUEST_METHOD', 'GET').upper() != 'POST':
    page('1154codex login', form())
else:
    data = body()
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', ''))
    accounts, salts = tiny_values(AUTH_DB), tiny_values(SALT_DB)
    valid = bool(re.fullmatch(r'[A-Za-z0-9]{3,20}', username) and username in accounts and username in salts and hash_password(password, str(salts[username])) == accounts[username])
    if not valid:
        page('1154codex login', form('Invalid Tails1154 username or password.'), '401 Unauthorized')
    else:
        cookie = http.cookies.SimpleCookie()
        cookie['auth'] = accounts[username]
        cookie['auth']['path'] = '/'
        cookie['auth']['max-age'] = 86400
        cookie['auth']['secure'] = True
        cookie['auth']['httponly'] = True
        cookie['auth']['samesite'] = 'Lax'
        print('Status: 303 See Other')
        print(cookie.output())
        print('Location: /cgi-bin/1154codex/index.py')
        print('Cache-Control: no-store\n')
