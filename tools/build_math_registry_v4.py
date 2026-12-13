#!/usr/bin/env python3
"""Build versioned 126-operation SHA-256 registry and Merkle root."""
from __future__ import annotations
import csv, hashlib, json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fahmyar_core.math_workbench import supported_math_operations
html=(ROOT/'fahmyar_core/assets/web/index.html').read_text(encoding='utf-8')
select=html.split('<select id="mathOperation"',1)[1].split('</select>',1)[0]
labels=dict(re.findall(r'<option value="([a-z0-9_.]+)">([^<]+)</option>',select))
operations=supported_math_operations()
canonical=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
sha=lambda x:hashlib.sha256(canonical(x).encode()).hexdigest()
phase_counts={p:sum(x['phase']==p for x in operations) for p in 'ABCDEF'}
assert phase_counts=={'A':0,'B':64,'C':28,'D':19,'E':14,'F':1},phase_counts
assert len(operations)==126
assert set(labels)=={x['operation'] for x in operations},(set(labels)-{x['operation'] for x in operations},{x['operation'] for x in operations}-set(labels))
records=[]
for item in operations:
 r={'operation':item['operation'],'domain':item['domain'],'phase':item['phase'],'label_fa':labels[item['operation']]}
 r['entry_sha256']=sha(r);records.append(r)
payload={'registry_version':'4.0','product_version':'0.5.0-alpha','engine_version':'0.5.0-alpha','count':126,
         'phase_counts':phase_counts,'solver_mode':'closed_deterministic_registry','universal_math_claim':False,'records':records}
payload['registry_sha256']=sha(payload)
level=[bytes.fromhex(x['entry_sha256']) for x in records]
while len(level)>1:
 if len(level)%2:level.append(level[-1])
 level=[hashlib.sha256(level[i]+level[i+1]).digest() for i in range(0,len(level),2)]
payload['merkle_root_sha256']=level[0].hex()
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/MATH_OPERATIONS_REGISTRY_v4.0.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (ROOT/'MATH_OPERATION_CATALOG_v4.0_FA.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['operation','domain','phase','label_fa','entry_sha256']);w.writeheader();w.writerows(records)
print(json.dumps({'count':126,'phase_counts':phase_counts,'entry_hashes':len(records),'registry_sha256':payload['registry_sha256'],'merkle_root_sha256':payload['merkle_root_sha256']},ensure_ascii=False,indent=2))
