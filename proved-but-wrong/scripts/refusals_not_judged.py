import json,re,collections
from pathlib import Path
from rattle_lab import corpus
W=Path('../lab/scratch/pb-mutants'); latest={}
for f in sorted(Path('data').glob('mutants.v1.?.jsonl')):
    for l in f.read_text().splitlines():
        r=json.loads(l)
        if r.get('rows'): latest[r['entry']]=r
names={e['id']:e['name'] for e in corpus.load('v1')}
smp={(s['entry'],s['mutant_id']) for s in json.load(open('data/refusals.sample.json'))}
c=collections.Counter(); by=collections.defaultdict(collections.Counter); inn=[]; ex={}
for e,r in latest.items():
    log=(W/names[e]/'dev.log').read_text(); x=re.split(r'\n===== run (\d+) only=(\S+)\n',log)
    runs=[(x[i+1],x[i+2]) for i in range(1,len(x)-2,3) if x[i+1]!='None']
    if len(runs)!=len(r['rows']): print('no log for',e,len(r['rows'])); continue
    for m,(g,t) in zip(r['rows'],runs):
        assert g==m['goal']
        if m['status']!='killed': continue
        errs=re.findall(r'(?m)^error: (.*)\n\s*(?:--> (\S+))?',t)
        proof=any("doesn't prove" in a or "proofs/ doesn't answer" in a or 'proofs/' in b for a,b in errs)
        if proof: k='proof'
        elif "no function's name starts with" in t: k='not found'
        elif errs and all('.rt' in b for a,b in errs): k='does not compile'
        else: k='other: '+(errs[0][0][:90] if errs else t[-200:])
        c[k]+=1; by[k][e.split(':')[1].split('@')[0]]+=1
        if (e,m['mutant_id']) in smp and k!='proof': inn.append((k,e[3:25],m['mutant_id'],errs[:1]))
        ex.setdefault(k,[]).append((e[3:28],m['op'],errs[:1]))
print(c); [print(k,dict(v)) for k,v in by.items() if k!='proof']
print(len(inn)); [print(i) for i in inn]
print(collections.Counter(o for _,o,_ in ex.get('does not compile',[])))
