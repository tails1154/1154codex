#!/usr/bin/env python3
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
os.environ['PATH_INFO'] = '/api/codex/rate-limit-reset-credits/consume'
exec(compile(open(os.path.join(os.path.dirname(__file__), '../../rate_limits.py'), encoding='utf-8').read(), 'rate_limits.py', 'exec'))
