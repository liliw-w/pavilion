"""Collect dated, publicly indexed metadata. Cache each completed Europe PMC query."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import urllib.parse, urllib.request, json, time, gzip
from queries import queries
CACHE=Path(__file__).resolve().parent/'experiment/cache'
def retrieve(job):
    name,start,end=job
    q='('+queries[name]+') AND FIRST_PDATE:['+start+' TO '+end+'] AND (SRC:MED OR SRC:PMC) AND NOT PUB_TYPE:"Preprint"'
    base=CACHE/('journals-'+start[:4])
    base.mkdir(parents=True,exist_ok=True)
    path=base/(start+'-'+name+'.json')
    if path.exists():return
    cursor='*';rows=[];size=400
    while True:
        for n in range(6):
            try:
                url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode(dict(query=q,format='json',cursorMark=cursor,pageSize=size,resultType='core'))
                req=urllib.request.Request(url,headers={'Accept-Encoding':'gzip','User-Agent':'PavilionLiteratureReview/1.0'})
                with urllib.request.urlopen(req,timeout=70) as r:
                    raw=r.read()
                    d=json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
                hits=d['hitCount'];page=d['resultList']['result']
                break
            except Exception as e:
                print(start,name,n,str(e)[:100],flush=True)
                if n==5:raise
                if n>=1:size=100
                time.sleep(2**n)
        for p in page:
            doi=p.get('doi','')
            source=p.get('journalInfo',{}).get('journal',{}).get('title') or p.get('bookOrReportDetails',{}).get('publisher') or ('Preprint' if p['source']=='PPR' else 'Europe PMC')
            rows.append(dict(types=p.get('pubTypeList',{}).get('pubType',[]),issn=p.get('journalInfo',{}).get('journal',{}).get('issn',''),journal=p.get('journalInfo',{}).get('journal',{}).get('title',''),id=p['source']+':'+p['id'],title=p.get('title',''),published=p.get('firstPublicationDate',''),source=source,doi=doi,url='https://doi.org/'+doi if doi else 'https://europepmc.org/article/'+p['source']+'/'+p['id'],summary=p.get('abstractText','')))
        print(start,name,len(rows),hits,flush=True)
        if len(rows)>=hits:break
        if not page or not d.get('nextCursorMark') or d['nextCursorMark']==cursor:raise ValueError(name)
        cursor=d['nextCursorMark']
        time.sleep(.35)
    rows=list({p['id']:p for p in rows}.values())
    assert len(rows)==hits,(name,len(rows),hits)
    path.write_text(json.dumps(dict(query=q,hits=hits,articles=rows),ensure_ascii=False))

def jobs(year):
    quarters = [('01-01','03-31'),('04-01','06-30'),('07-01','09-30'),('10-01','12-31')]
    return [(name, f'{year}-{start}', f'{year}-{end}')
            for name in sorted(queries, key=lambda k:k!='cell') for start,end in quarters]


def fetch_year(year):
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(retrieve, jobs(year)))
