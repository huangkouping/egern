#!/usr/bin/env python3
"""Regression checks for local-first Caiyun three-way YAML merges."""
import importlib.util
import sys
from tempfile import TemporaryDirectory

import yaml
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
spec = importlib.util.spec_from_file_location('caiyun_sync', root / 'scripts/sync-colorfulclouds.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
merge = mod.merge_value

def check(base, local, incoming, expected):
    actual = merge(base, local, incoming)
    assert actual == expected, (actual, expected)

check({'a': 1}, {'a': 1}, {'a': 2}, {'a': 2})
check({'a': 1}, {'a': 9}, {'a': 1}, {'a': 9})
check({'a': 1, 'b': 1}, {'a': 9, 'b': 1}, {'a': 1, 'b': 2}, {'a': 9, 'b': 2})
check({'a': 1}, {'a': 9}, {'a': 2}, {'a': 9})
check({'rules': ['old']}, {'rules': ['old', 'local']},
      {'rules': ['old', 'upstream']}, {'rules': ['old', 'local', 'upstream']})
check({'rules': ['old']}, {'rules': []},
      {'rules': ['old', 'upstream']}, {'rules': ['upstream']})
base = {'scriptings': [{'http_response': {'name': 'a', 'timeout': 10, 'match': 'old'}}]}
local = {'scriptings': [{'http_response': {'name': 'a', 'timeout': 20, 'match': 'old'}}]}
upstream = {'scriptings': [{'http_response': {'name': 'a', 'timeout': 10, 'match': 'new'}},
                          {'http_response': {'name': 'b', 'timeout': 10}}]}
check(base, local, upstream,
      {'scriptings': [{'http_response': {'name': 'a', 'timeout': 20, 'match': 'new'}},
                      {'http_response': {'name': 'b', 'timeout': 10}}]})
with TemporaryDirectory() as tmp:
    mod.MODULE = Path(tmp) / 'module.yaml'
    for status in ('ok', 'failed'):
        meta = {'status': status, 'module_updated_at': '2026-11-10 09:47'}
        version = mod.build('test')
        mod.write_module(version, meta)
        raw = mod.MODULE.read_text()
        panel = mod.description(meta)
        assert 'description: |-\n' + ''.join(f'  {line}\n' for line in panel.splitlines()) in raw
        assert 'compat_arguments_desc: |' not in raw
        parsed = yaml.safe_load(raw)
        assert parsed.pop('description') == parsed.pop('compat_arguments_desc') == panel
        assert parsed == {key: value for key, value in version.items()
                          if key not in ('description', 'compat_arguments_desc')}

print('Caiyun merge and panel regression checks passed')
