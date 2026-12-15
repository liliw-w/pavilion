"""Local semantic scoring with a frozen SPECTER2 calibration distribution."""
import os, json, hashlib, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parent
EXP=ROOT/'experiment'
CACHE=EXP/'cache'
PROFILES=json.loads((EXP/'profiles.json').read_text())
QUERIES=sum(PROFILES.values(),[])
def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False).encode()).hexdigest()

def key(pair):
    return digest(['specter2-v1',*pair])

def blend(kw,percentiles):
    # Hundredths of a percentile, 50:50, then round half up to one decimal.
    return [((100*k+round(100*p)+10)//20)/10 for k,p in zip(kw,percentiles)]

def connect():
    CACHE.mkdir(exist_ok=True)
    db=sqlite3.connect(CACHE/'specter.sqlite',timeout=60)
    db.execute('CREATE TABLE IF NOT EXISTS vectors (id TEXT PRIMARY KEY, v BLOB NOT NULL)')
    return db

def populate(db,pairs):
    """Only new texts require model inference. Store normalized CLS vectors."""
    import numpy as np
    seen={r[0] for r in db.execute('SELECT id FROM vectors')}
    missing={key(p):p for p in pairs if key(p) not in seen}
    if not missing:return
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import torch
    from adapters import AutoAdapterModel
    from transformers import AutoTokenizer
    torch.set_num_threads(4)
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    base=EXP/'models'/'specter2_base'
    tok=AutoTokenizer.from_pretrained(str(base),local_files_only=True)
    model=AutoAdapterModel.from_pretrained(str(base),local_files_only=True)
    model.load_adapter(str(EXP/'models'/'specter2'),load_as='papers',source='local',set_active=True)
    model.set_active_adapters('papers')
    assert model.active_adapters.flatten()=={'papers'}
    model.eval().to(device)
    if device=='mps':model.half()
    print('Encoding',len(missing),device,flush=True)
    ids=tok([t+tok.sep_token+ab for t,ab in missing.values()],truncation=True,max_length=512,return_attention_mask=False)['input_ids']
    jobs=sorted(zip(missing,ids),key=lambda x:len(x[1]))
    batch=24 if device=='mps' else 8
    with torch.inference_mode():
        for j in range(0,len(jobs),batch):
            items=jobs[j:j+batch]
            width=((len(items[-1][1])+63)//64)*64
            x=torch.tensor([i+[tok.pad_token_id]*(width-len(i)) for _,i in items],device=device)
            v=model(input_ids=x,attention_mask=(x!=tok.pad_token_id).long()).last_hidden_state[:,0,:].float().cpu().numpy()
            v/=np.linalg.norm(v,axis=1,keepdims=True)
            if not np.isfinite(v).all():raise ValueError('Invalid SPECTER2 output')
            with db:
                db.executemany('INSERT OR IGNORE INTO vectors VALUES (?,?)',[(k,vec.astype('<f4').tobytes()) for (k,_),vec in zip(items,v)])
            if j%(batch*10)==0:print(j+len(items),width,flush=True)

def keywords(pairs,score):
    """Invalidate the incremental keyword cache when any rule changes."""
    version=hashlib.sha256((ROOT/'priority.py').read_bytes()).hexdigest()
    with connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS keyword (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        for j,(title,summary) in enumerate(pairs):
            ident=digest([version,title,summary])
            found=db.execute('SELECT payload FROM keyword WHERE id=?',(ident,)).fetchone()
            if found:
                yield json.loads(found[0])
            else:
                value=score(dict(title=title,summary=summary),all_topics=True)
                db.execute('INSERT OR REPLACE INTO keyword VALUES (?,?)',(ident,json.dumps(value)))
                yield value
            if j%250==0:db.commit()
    db.close()

def semantic(pairs):
    import numpy as np
    ref=np.load(ROOT/'specter-reference.npz',allow_pickle=False)
    if ref['profile'].item()!=digest(PROFILES):
        raise ValueError('The research queries have changed. Recalibrate before rebuilding.')
    if not pairs:return []
    with connect() as db:
        populate(db,pairs)
        vectors=np.stack([np.frombuffer(db.execute('SELECT v FROM vectors WHERE id=?',(key(pair),)).fetchone()[0],dtype='<f4') for pair in pairs])
    db.close()
    cosines=vectors@ref['queries'].T
    assert np.isfinite(cosines).all() and cosines.shape[1]==len(QUERIES)
    results=[([],[],[]) for _ in pairs]
    offset=0
    for profile in PROFILES.values():
        block=slice(offset,offset+len(profile))
        reference=np.sort(ref['scores'][:,block].max(axis=1))
        docs=cosines[:,block]
        peak=docs.max(axis=1)
        nearest=docs.argmax(axis=1)+offset
        pct=50*(np.searchsorted(reference,peak,'left')+np.searchsorted(reference,peak,'right'))/len(reference)
        for i,(sem,match,raw) in enumerate(results):
            sem.append(round(float(pct[i]),2))
            match.append(int(nearest[i]))
            raw.append(round(float(peak[i]),6))
        offset+=len(profile)
    return results
