#!/usr/bin/env python3
"""Static blueprint validation; does not test an implemented app."""
import json, re, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
spec=root/'.kiro/specs/twiggy-genie'
req=(spec/'requirements.md').read_text(encoding="utf-8")
tasks=(spec/'tasks.md').read_text(encoding="utf-8")
ids=set(re.findall(r'^### (REQ-[A-Z]+-\d+)',req,re.M))
assert len(ids)==48
missing=sorted(i for i in ids if i not in tasks)
assert not missing,missing
taskids=re.findall(r'^- \[ \] \*\*T(\d+) —',tasks,re.M)
assert taskids==[f'{i:02d}' for i in range(1,34)],taskids
for f in ['ARCHITECTURE.md','README_START_HERE.md','BUILD_WITH_KIRO_OR_CODEX.md','docs/MCP_CONTRACT.md','docs/SECURITY_AND_SAFETY.md','docs/EVAL_PLAN.md','docs/DATA_AUDIT.md','contracts/simulation-config.json','contracts/mcp-tools.json']:
 assert (root/f).is_file(),f
m=json.loads((root/'contracts/mcp-tools.json').read_text(encoding="utf-8")); t=m['tools']; names=[x['name'] for x in t]
base=['search_restaurants','get_menu','add_to_cart','view_cart','preview_order','place_order','track_order','cancel_order']
assert [x['name'] for x in t if x['competitionRequired']]==base
assert len(set(names))==len(names)==13
for x in t:
 assert x['inputSchema']['type']=='object'
 assert x['inputSchema']['additionalProperties'] is False
 assert 'user_id' not in x['inputSchema']['properties']
 assert 'outputSchema' in x
assert next(x for x in t if x['name']=='place_order')['inputSchema']['required']==['confirmation_id']
try:
 from jsonschema import Draft202012Validator
 for x in t:
  for key in ('inputSchema','outputSchema'): Draft202012Validator.check_schema(x[key])
 place=Draft202012Validator(next(x for x in t if x['name']=='place_order')['inputSchema'])
 assert not place.is_valid({})
 assert not place.is_valid({'confirmation_id':'x','user_id':'wrong'})
 assert place.is_valid({'confirmation_id':'valid-shape-not-real-token'})
 print('JSON Schema syntax and sample validation passed.')
except ImportError:
 print('Optional jsonschema unavailable; structural checks only.')
subprocess.run([sys.executable,str(root/'scripts/audit_dataset.py')],check=True)
print(f'Blueprint verified: {len(ids)} requirements traced, {len(taskids)} unchecked build tasks, {len(t)} schemas including all 8 required tools.')
