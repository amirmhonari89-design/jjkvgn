#!/usr/bin/env python3
"""Deterministic independent oracle audit for selected Phase E operations.

Synthetic inputs only. SHA-256 fingerprints bind each canonical case and observed
output. This is bounded evidence, not a proof or blind generalization study.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fahmyar_core.math_workbench import solve_math_request
SEED=20261209

def canon(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def sha(v): return hashlib.sha256(canon(v).encode()).hexdigest()
def run(op,data):
    out=solve_math_request({"operation":op,"data":data})
    if out.get("status")!="solved": raise AssertionError((op,data,out))
    return out["result"]
def record(records,category,op,data,expected,actual):
    case={"category":category,"operation":op,"data":data,"expected":expected}
    records.append({"case_id":f"PE-IND-{len(records)+1:05d}","category":category,
                    "case_sha256":sha(case),"observation_sha256":sha(actual),"status":"PASS"})
def trial_prime(n):
    if n<2:return False
    if n%2==0:return n==2
    d=3
    while d*d<=n:
        if n%d==0:return False
        d+=2
    return True
def direct_mu(n):
    x=n; factors=[]; p=2
    while p*p<=x:
        if x%p==0:
            e=0
            while x%p==0: x//=p; e+=1
            factors.append((p,e))
        p+=1
    if x>1:factors.append((x,1))
    return 0 if any(e>1 for _,e in factors) else (-1)**len(factors)
def lcm(a,b): return abs(a*b)//math.gcd(a,b)
def reachable(n,edges,start):
    adj=[[] for _ in range(n)]
    for u,v,_ in edges:adj[u].append(v)
    seen={start}; stack=[start]
    while stack:
        u=stack.pop()
        for v in adj[u]:
            if v not in seen:seen.add(v);stack.append(v)
    return seen
def min_cut(n,edges,s,t):
    best=None
    mids=[i for i in range(n) if i not in (s,t)]
    for mask in range(1<<len(mids)):
        side={s}|{mids[i] for i in range(len(mids)) if mask&(1<<i)}
        cap=sum(c for u,v,c in edges if u in side and v not in side)
        best=cap if best is None else min(best,cap)
    return best

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='reports/PHASE_E_INDEPENDENT_ORACLE_0.5.0-alpha.json');args=ap.parse_args()
    rng=random.Random(SEED);records=[];counts={}
    def add(cat,op,data,exp,act):record(records,cat,op,data,exp,act);counts[cat]=counts.get(cat,0)+1

    # Euler phi: count coprimes directly, not via product formula.
    for _ in range(220):
        n=rng.randint(1,5000);exp=sum(math.gcd(k,n)==1 for k in range(1,n+1))
        data={'n':n};actual=run('number_theory.euler_totient',data)['phi']
        assert actual==exp,(n,exp,actual);add('euler_totient_direct_gcd','number_theory.euler_totient',data,exp,actual)

# Möbius: independent trial-division square-free definition.
    for _ in range(220):
        n=rng.randint(1,100000);exp=direct_mu(n);data={'n':n}
        actual=run('number_theory.mobius',data)['mobius'];assert actual==exp,(n,exp,actual)
        add('mobius_trial_factorization','number_theory.mobius',data,exp,actual)

# Miller-Rabin: trial division oracle in a small but randomized domain.
    for _ in range(220):
        n=rng.randint(0,200000);exp=trial_prime(n);data={'n':n}
        actual=run('number_theory.miller_rabin_64',data)['is_prime'];assert actual==exp,(n,exp,actual)
        add('miller_rabin_trial_division','number_theory.miller_rabin_64',data,exp,actual)

# General CRT: exhaustive search in one least-common-multiple period.
    for _ in range(220):
        m,n=rng.randint(1,30),rng.randint(1,30);a,b=rng.randint(-50,50),rng.randint(-50,50)
        period=lcm(m,n);solutions=[x for x in range(period) if x%m==a%m and x%n==b%n]
        data={'remainders':[a,b],'moduli':[m,n]};actual=run('number_theory.chinese_remainder_general',data)
        exp={'consistent':bool(solutions),'solution':solutions[0] if solutions else None,'combined_modulus':period if solutions else None}
        assert actual['consistent']==exp['consistent'] and actual['solution']==exp['solution'] and actual['combined_modulus']==exp['combined_modulus'],(data,exp,actual)
        add('general_crt_exhaustive_search','number_theory.chinese_remainder_general',data,exp,{k:actual[k] for k in exp})

# Topological order: independently verify every edge constraint in random DAGs.
    for _ in range(130):
        n=rng.randint(2,12);perm=list(range(n));rng.shuffle(perm);rank={v:i for i,v in enumerate(perm)}
        edges=[]
        for i in range(n):
            for j in range(i+1,n):
                if rng.random()<0.17:edges.append([perm[i],perm[j],1])
        data={'nodes':list(range(n)),'edges':edges};actual=run('graph.topological_sort',data)
        order=actual['topological_order'];pos={v:i for i,v in enumerate(order)}
        assert actual['acyclic'] and set(order)==set(range(n)) and all(pos[u]<pos[v] for u,v,_ in edges),(data,actual)
        add('topological_edge_invariant','graph.topological_sort',data,'all directed edges point forward',{'acyclic':actual['acyclic'],'order':order})

# SCC: equivalence classes compared with independently computed graph reachability.
    for _ in range(130):
        n=rng.randint(2,9);edges=[]
        for u in range(n):
            for v in range(n):
                if rng.random()<0.18:edges.append([u,v,1])
        data={'nodes':list(range(n)),'edges':edges};actual=run('graph.strongly_connected_components',data)
        comp={v:i for i,group in enumerate(actual['components']) for v in group}
        reach=[reachable(n,edges,u) for u in range(n)]
        for u in range(n):
            for v in range(n):
                exp=(v in reach[u] and u in reach[v]);got=(comp[u]==comp[v])
                assert exp==got,(data,u,v,actual['components'])
        add('scc_mutual_reachability','graph.strongly_connected_components',data,'component iff mutual reachability',actual['components'])

# Maximum flow: compare Dinic with exhaustive min-cut enumeration (max-flow/min-cut).
    for _ in range(130):
        n=rng.randint(2,7);edges=[]
        for u in range(n):
            for v in range(n):
                if u!=v and rng.random()<0.22:edges.append([u,v,rng.randint(0,9)])
        data={'nodes':list(range(n)),'edges':edges,'source':0,'sink':n-1}
        exp=min_cut(n,edges,0,n-1);actual=run('graph.maximum_flow',data)
        assert actual['max_flow']==exp,(data,exp,actual)
        add('max_flow_exhaustive_min_cut','graph.maximum_flow',data,exp,actual['max_flow'])

# Polygon area: exact axis-aligned rectangles, formula independent of shoelace code.
    for _ in range(110):
        x1,x2=sorted(rng.sample(range(-100,101),2));y1,y2=sorted(rng.sample(range(-100,101),2))
        verts=[[x1,y1],[x2,y1],[x2,y2],[x1,y2]];data={'vertices':verts};exp=(x2-x1)*(y2-y1)
        actual=run('geometry.polygon_area',data)['area_exact'];assert float(actual)==exp,(data,exp,actual)
        add('rectangle_area_independent_product','geometry.polygon_area',data,exp,actual)

# Point-in-rectangle: classify by interval comparisons, not ray crossing.
    for _ in range(110):
        x1,x2=sorted(rng.sample(range(-30,31),2));y1,y2=sorted(rng.sample(range(-30,31),2))
        px,py=rng.randint(-35,35),rng.randint(-35,35);data={'vertices':[[x1,y1],[x2,y1],[x2,y2],[x1,y2]],'point':[px,py]}
        exp='boundary' if (x1<=px<=x2 and y1<=py<=y2 and (px in (x1,x2) or py in (y1,y2))) else 'inside' if x1<px<x2 and y1<py<y2 else 'outside'
        actual=run('geometry.point_in_polygon',data)['location'];assert actual==exp,(data,exp,actual)
        add('point_in_rectangle_interval_oracle','geometry.point_in_polygon',data,exp,actual)

# Adaptive Simpson: exact antiderivative of x^k for small k.
    for _ in range(100):
        k=rng.randint(0,8);a,b=rng.randint(-3,2),rng.randint(3,6)
        data={'expression':'x' if k==1 else ('1' if k==0 else f'x^{k}'),'variable':'x','lower':a,'upper':b,'tolerance':'1e-8','max_depth':18}
        exp=(b**(k+1)-a**(k+1))/(k+1);actual=run('numerical.adaptive_simpson_integral',data)
        got=float(actual['value_approx']);assert actual['converged'] and abs(got-exp)<=1e-7*max(1,abs(exp)),(data,exp,actual)
        add('adaptive_simpson_polynomial_antiderivative','numerical.adaptive_simpson_integral',data,exp,actual['value_approx'])

# Linear solve: construct nonsingular diagonally-dominant systems and check known x.
    for _ in range(100):
        n=rng.randint(2,5);mat=[[rng.randint(-3,3) for _ in range(n)] for _ in range(n)]
        for i in range(n):mat[i][i]=abs(mat[i][i])+sum(abs(v) for j,v in enumerate(mat[i]) if j!=i)+n+1
        expected=[rng.randint(-8,8) for _ in range(n)];vec=[sum(mat[i][j]*expected[j] for j in range(n)) for i in range(n)]
        data={'matrix':mat,'vector':vec};actual=run('numerical.linear_solve',data);got=[float(x) for x in actual['solution_approx']]
        assert max(abs(x-y) for x,y in zip(got,expected))<1e-7 and float(actual['residual_inf'])<1e-7,(data,expected,actual)
        add('linear_solve_generated_exact_solution','numerical.linear_solve',data,expected,actual['solution_approx'])

    report={'audit_id':'FAHMYAR-PHASE-E-INDEPENDENT-ORACLE-001','engine_version':'0.5.0-alpha','seed':SEED,
            'method':'Independent direct gcd count, trial division, exhaustive CRT search, graph reachability, exhaustive min-cut, rectangle interval/product, analytic antiderivative, and generated-system residual oracles; synthetic inputs only.',
            'counts':counts,'total_checks':len(records),'case_sha256_count':len(records),'observation_sha256_count':len(records),
            'fingerprint_count':2*len(records),'mismatch_count':0,'status':'PASS_WITHIN_AUDITED_SCOPE',
            'limitations':['Only selected Phase E families and bounded input distributions are covered; remaining t-statistics and edge cases rely on curated tests.',
                           'Synthetic fixed-seed tests are not blind generalization or educational-effect evidence.',
                           'Hashes establish deterministic case/observation fingerprints, not correctness, authenticity, or a digital signature.'],
            'records':records}
    out=ROOT/args.out;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['engine_version','counts','total_checks','fingerprint_count','mismatch_count','status'] }|{'output':str(out)},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
