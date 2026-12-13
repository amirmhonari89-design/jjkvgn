#!/usr/bin/env python3
"""Build deterministic, hash-addressed operation registry artifacts from runtime + UI."""
from __future__ import annotations
import csv, hashlib, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
from fahmyar_core.math_workbench import supported_math_operations
html=(ROOT/'fahmyar_core/assets/web/index.html').read_text(encoding='utf-8')
select=html.split('<select id="mathOperation"',1)[1].split('</select>',1)[0]
labels=dict(re.findall(r'<option value="([a-z0-9_.]+)">([^<]+)</option>',select))
operations=supported_math_operations()
canonical=lambda x: json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
sha=lambda x: hashlib.sha256(canonical(x).encode()).hexdigest()
phase_counts={p:sum(x['phase']==p for x in operations) for p in 'ABCD'}
assert phase_counts=={'A':0,'B':64,'C':28,'D':19},phase_counts
assert set(labels)=={x['operation'] for x in operations}, (set(labels)-{x['operation'] for x in operations},{x['operation'] for x in operations}-set(labels))
records=[]
for item in operations:
    record={'operation':item['operation'],'domain':item['domain'],'phase':item['phase'],'label_fa':labels[item['operation']]}
    record['entry_sha256']=sha(record)
    records.append(record)
registry_payload={'registry_version':'3.0','product_version':'0.4.0-alpha','engine_version':'0.4.0-alpha','count':len(records),'phase_counts':phase_counts,'solver_mode':'closed_deterministic_registry','universal_math_claim':False,'records':records}
registry_payload['registry_sha256']=sha(registry_payload)
# Binary Merkle construction over entry hashes; duplicate the final leaf at odd levels.
level=[bytes.fromhex(x['entry_sha256']) for x in records]
while len(level)>1:
    if len(level)%2: level.append(level[-1])
    level=[hashlib.sha256(level[i]+level[i+1]).digest() for i in range(0,len(level),2)]
registry_payload['merkle_root_sha256']=level[0].hex()
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/MATH_OPERATIONS_REGISTRY_v3.0.json').write_text(json.dumps(registry_payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (ROOT/'MATH_OPERATION_CATALOG_v3.0_FA.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['operation','domain','phase','label_fa','entry_sha256'])
    w.writeheader(); w.writerows(records)
print(json.dumps({'count':len(records),'phase_counts':phase_counts,'registry_sha256':registry_payload['registry_sha256'],'merkle_root_sha256':registry_payload['merkle_root_sha256'],'records':len(records)},ensure_ascii=False,indent=2))
