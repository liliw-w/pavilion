"""Check notices against exact identifiers and keep saved items addressable."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import re
import citations
from sources import epmc

def status(p):
    title=p.get('title') or p.get('t','')
    kinds={k.lower() for k in p.get('pubTypeList',{}).get('pubType',[])}
    links={str(c.get('type','')).lower() for c in p.get('commentCorrectionList',{}).get('commentCorrection',[])}
    if re.match(r'^\s*\[?withdrawn\b',title,re.I) or 'withdrawn publication' in kinds:
        return 'Withdrawn'
    if (p.get('isRetracted')=='Y' or 'retracted publication' in kinds or
        'retraction in' in links or re.match(r'^\s*\[?retracted\b',title,re.I)):
        return 'Retracted'
    if any('expression of concern in' in k for k in links):return 'Expression of concern'
    if any(k in ('erratum in','correction in') for k in links):return 'Correction'

def identifier(p):
    return citations.doi(p.get('url') or p.get('doi',''))

def lookup(ids):
    query=' OR '.join('DOI:"'+k+'"' for k in ids)
    found={}
    for p in epmc(query,150):
        k=(p.get('doi') or '').lower()
        if k in ids:
            notice=status(p)
            if k not in found or notice in ('Withdrawn','Retracted') or not found[k]:
                found[k]=notice
    return found

def audit(rows):
    ids=sorted({identifier(p) for p in rows if not p.get('url','').startswith('https://arxiv.org/')}-{None})
    ids=[k for k in ids if re.fullmatch(r'10\.[0-9]+/[-._;()/a-z0-9]+',k)]
    found={}
    with ThreadPoolExecutor(4) as pool:
        for i,part in enumerate(pool.map(lookup,[ids[i:i+40] for i in range(0,len(ids),40)])):
            found.update(part)
            if i%10==0:print('Status checks',i+1,len(found),flush=True)
    print('Matched DOI records',len(found),'/',len(ids),Counter(found.values()))
    return found

def apply(rows,found):
    for p in rows:
        notice=status(p) or found.get(identifier(p))
        if notice and (not p.get('blocked') or notice in ('Withdrawn','Retracted')):
            p['alert']=notice
        if p.get('alert') in ('Retracted','Withdrawn'):p['blocked']=True

def openalex(rows):
    """Secondary coverage for preprints and journals. Never clear a known warning."""
    from sources import request
    from urllib.parse import urlencode
    import json
    ids=sorted({identifier(p) for p in rows}-{None})
    def batch(keys):
        args=urlencode({'filter':'doi:'+'|'.join(keys),'per_page':100,'select':'doi,is_retracted'},safe='/:|')
        parts=json.loads(request('https://api.openalex.org/works?'+args))['results']
        return {citations.doi(p['doi']):'Retracted' if p.get('is_retracted') else None
                for p in parts if p.get('doi') and citations.doi(p['doi']) in keys}
    found={}
    with ThreadPoolExecutor(3) as pool:
        for i,part in enumerate(pool.map(batch,[ids[i:i+45] for i in range(0,len(ids),45)])):
            found.update(part)
            if i%20==0:print('OpenAlex status',i+1,len(found),flush=True)
    print('OpenAlex status',len(found),Counter(found.values()))
    return found
