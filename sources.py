"""Retrieve newly indexed abstracts and publication metadata. No credentials."""
import urllib.parse, urllib.request, json, time, gzip, html, re, unicodedata
from urllib.parse import unquote
import xml.etree.ElementTree as ET
from queries import queries, terms
from datetime import date
def clean(s):
    return ' '.join(re.sub('<[^>]{1,100}>',' ',html.unescape(s or '')).split())
def keys(p):
    t=re.sub(r'[\W_]','',unicodedata.normalize('NFKC',p['title']).lower())
    if len(t)>14: yield 't:'+t
    url=unquote(p['url']).lower().split('#')[0]
    if re.search(r'^(?:https?://)?(?:www[.])?arxiv[.]org/',url): url=re.sub(r'v\d+$','',url.replace('/pdf/','/abs/').removesuffix('.pdf'))
    yield 'u:'+re.sub('^https?://(www[.])?','',url.split('?')[0] if 'id=' not in url else url).rstrip('/')
    for src in (p.get('doi'),url,p.get('id')):
        m=re.search(r'10\.\d{4,9}/[-._;()/a-z0-9]+',str(src).lower())
        if m:
            yield 'd:'+re.sub(r'v\d+$','',m[0].rstrip('./'))

def request(url):
    for attempt in range(4):
        try:
            req=urllib.request.Request(url,headers={'Accept-Encoding':'gzip','User-Agent':'Pavilion/1.0 (+https://github.com/liliw-w/pavilion)'})
            with urllib.request.urlopen(req,timeout=80) as r:
                body=r.read()
            if not body:raise ValueError('Empty response')
            return gzip.decompress(body) if body.startswith(b'\x1f\x8b') else body
        except Exception:
            if attempt==3:raise
            time.sleep(5*2**attempt)

def epmc(query,size=250):
    cursor='*'
    while True:
        url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode(
          dict(query=query,pageSize=size,format='json',resultType='core',cursorMark=cursor))
        result=json.loads(request(url))
        page=result['resultList']['result']
        yield from page
        if not page or len(page)<size:return
        mark=result.get('nextCursorMark')
        if not mark or mark==cursor:return
        cursor=mark
        time.sleep(.5)

def europe(start,end,queries=queries):
    from integrity import status
    seen=set()
    for name,query in queries.items():
        for p in epmc(f'({query}) AND FIRST_PDATE:[{start} TO {end}] AND (SRC:MED OR SRC:PPR OR SRC:PMC)'):
            identifier=p['source']+':'+p['id']
            if identifier in seen:continue
            seen.add(identifier)
            if any(t.lower() in ('retraction of publication','correction','published erratum','expression of concern') for t in p.get('pubTypeList',{}).get('pubType',[])):continue
            doi=p.get('doi','')
            source=p.get('journalInfo',{}).get('journal',{}).get('title') or p.get('bookOrReportDetails',{}).get('publisher') or ('Preprint' if p['source']=='PPR' else 'Europe PMC')
            url='https://doi.org/'+doi if doi else 'https://europepmc.org/article/'+p['source']+'/'+p['id']
            yield dict(id=identifier,alert=status(p),title=clean(p.get('title')),source=clean(source),date=p.get('firstPublicationDate',''),doi=doi,url=url,summary=clean(p.get('abstractText')))
        print(name,len(seen),flush=True)

def arxiv(start,end):
    query='('+' OR '.join('ti:"'+s+'"' for s in terms)+') AND submittedDate:['+start.replace('-','')+'0000 TO '+end.replace('-','')+'2359]'
    count=0
    while True:
        url='https://export.arxiv.org/api/query?'+urllib.parse.urlencode(dict(search_query=query,start=count,max_results=200,sortBy='submittedDate'))
        root=ET.fromstring(request(url))
        total=int(root.findtext('{*}totalResults'))
        rows=root.findall('{*}entry')
        for p in rows:
            link=p.findtext('{*}id').replace('http://','https://')
            if not link.startswith('https://arxiv.org/abs/'):raise ValueError('Invalid arXiv record')
            comment=p.findtext('{*}comment') or ''
            withdrawn=re.search(r'\b(?:this (?:paper|article|manuscript|preprint) (?:has been |is |was )?withdrawn|withdrawn by (?:the )?authors?)\b',comment,re.I)
            yield dict(alert='Withdrawn' if withdrawn else None,title=clean(p.findtext('{*}title')),summary=clean(p.findtext('{*}summary')),url=link,source='arXiv',date=p.findtext('{*}published')[:10])
        count+=len(rows)
        if count>=total:return
        if not rows:raise ValueError('arXiv pagination stopped')
        time.sleep(4)
