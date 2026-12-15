"""Publish normalized SPECTER2 vectors for public records, never user data."""
import hashlib
import json
from pathlib import Path
import hybrid

INDEX = Path('docs/embeddings.json')
BINARY = Path('docs/embeddings.bin')

def build(doc):
    from update import read, put
    pairs = {}
    for field in ('papers','pastPapers','foundations'):
        for p in read(doc,field):
            if 'i' in p:
                pairs[str(p['i'])]=(p['t'], '' if p['titleOnly'] else p['summary'])
            else:
                pairs['doi:'+p['doi']]=(p['title'],p['contribution']+' '+p['impact'])
    existing={}
    if INDEX.exists() and BINARY.exists():
        keys=json.loads(INDEX.read_text())
        blob=BINARY.read_bytes()
        if len(blob)==len(keys)*768:
            existing={k:blob[i*768:(i+1)*768] for i,k in enumerate(keys)}
    hashes=[hybrid.key(pair) for pair in pairs.values()]
    missing=[pair for pair in pairs.values() if hybrid.key(pair) not in existing]
    if missing:
        import numpy as np
        with hybrid.connect() as db:
            hybrid.populate(db,missing)
            for pair in missing:
                k=hybrid.key(pair)
                v=np.frombuffer(db.execute('SELECT v FROM vectors WHERE id=?',(k,)).fetchone()[0],dtype='<f4')
                assert v.size==768 and np.isfinite(v).all() and v.max()>0
                existing[k]=np.rint(127*v/np.max(np.abs(v))).astype('i1').tobytes()
    blob=b''.join(existing[k] for k in hashes)
    INDEX.write_text(json.dumps(hashes,separators=(',',':')))
    BINARY.write_bytes(blob)
    return put(doc,'embeddingIndex',dict(version=hashlib.sha256(blob).hexdigest()[:16],ids=list(pairs)))
