#!/usr/bin/env python3
import http.cookies
print('Status: 303 See Other')
cookie = http.cookies.SimpleCookie()
cookie['auth'] = ''
cookie['auth']['path'] = '/'
cookie['auth']['max-age'] = 0
cookie['auth']['expires'] = 'Thu, 01 Jan 1970 00:00:00 GMT'
cookie['auth']['secure'] = True
cookie['auth']['httponly'] = True
print(cookie.output())
print('Location: /cgi-bin/1154codex/index.py')
print()
