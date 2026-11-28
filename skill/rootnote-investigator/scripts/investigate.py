#!/usr/bin/env python3
"""Track-04 skill helper. Read-only; stdout JSON or terse summary."""
import argparse, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from engine import complete_investigation

p=argparse.ArgumentParser()
g=p.add_mutually_exclusive_group(required=True)
g.add_argument('--fixture',type=Path)
g.add_argument('--live',action='store_true')
p.add_argument('--json',action='store_true')
a=p.parse_args()
if a.live:
    from server import read_flagsmith
    s=read_flagsmith()
else:
    s=json.loads(a.fixture.read_text())
result=complete_investigation(s)
if a.json:
    print(json.dumps(result,indent=2))
else:
    print('Source:',s['source'],'| Reproduced:',result['reproduced'],'| Code:',result['observed']['code'])
    print('Minimal failure sets:',result['minimal_failure_sets'])
    print('Verified repairs:',[x['changes'] for x in result['root_cause_diff']['minimum_repairs']])
    print('Runs:',result['runs'])
sys.exit(0 if result['reproduced'] else 2)
