"""Fetch cumulative OpenAlex citations for the displayed version of each paper."""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen


def doi(url):
    url = unquote(url).lower().split('#')[0]
    if 'nature.com/articles/' in url:
        return '10.1038/' + url.split('/articles/')[1].split('?')[0].removesuffix('.pdf')
    if 'arxiv.org/abs/' in url:
        return '10.48550/arxiv.' + re.sub(r'v\d+$', '', url.split('/abs/')[1].split('?')[0])
    m = re.search(r'10\.\d{4,9}/[^?&\s]+', url)
    if not m:
        return None
    value = m[0].rstrip('/')
    if 'rxiv.org/content/' in url:
        value = re.sub(r'v\d+(?:\.full|\.abstract|\.pdf)*$', '', value)
    return value


def fetch(ids, include_dates=False):
    args = urlencode({'filter':'doi:'+'|'.join(ids),'per_page':100,'select':'doi,cited_by_count,publication_date'},safe='/:|')
    url = 'https://api.openalex.org/works?' + args
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers={'User-Agent':'Pavilion/1.0 (+https://github.com/liliw-w/pavilion)'}),timeout=35) as res:
                rows = json.load(res)['results']
            result = {}
            for row in rows:
                k = doi(row['doi'] or '')
                n = row['cited_by_count']
                if k in ids and type(n) is int and n >= 0:
                    if include_dates:
                        result[k] = (n, row.get('publication_date'))
                    else:
                        result[k] = max(n,result.get(k,0))
            return result
        except Exception as exc:
            if attempt == 3:
                print('::warning::OpenAlex batch unavailable',str(exc)[:80],flush=True)
                return {}
            time.sleep(3*2**attempt)


def collect(papers):
    ids = sorted({doi(p['url']) for p in papers} - {None})
    batches = [ids[i:i+45] for i in range(0,len(ids),45)]
    counts = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, result in enumerate(pool.map(fetch,batches),1):
            counts.update(result)
            if i%10==0 or i==len(batches):
                print('OpenAlex',i,'/',len(batches),'matched',len(counts),'of',len(ids),flush=True)
    return counts


def apply(papers, counts, today, previous):
    """Carry a missed lookup forward only for the same version."""
    for p in papers:
        identifier = doi(p['url'])
        if identifier in counts:
            p.update(citations=counts[identifier], citedOn=str(today))
        elif identifier in previous:
            p.update(previous[identifier])
        else:
            p.pop('citations', None)
            p.pop('citedOn', None)

def refresh_foundations(papers, today, records=None):
    """Update displayed metrics without changing the editorial ranking."""
    ids = [doi(p['doi']) for p in papers]
    if records is None:
        records = {}
        for i in range(0, len(ids), 40):
            records.update(fetch(ids[i:i+40], include_dates=True))
    for paper, identifier in zip(papers, ids):
        if identifier not in records:
            continue
        n, published = records[identifier]
        published = published or paper.get('date')
        if not published or published > str(today):
            continue
        paper.update(date=published, citations=n, citedOn=str(today))
    if len(records) < len(set(ids)):
        print('::warning::Some Foundations lookups were unavailable. Retaining previous metrics.')


def snapshots(rows, previous):
    """A dated observation follows the exact DOI, not the UI id of a merged draft."""
    from datetime import date
    def identity(p):
        return doi(p.get('url') or p['doi'])
    prior={identity(p):p for p in previous if identity(p)}
    for p in rows:
        old=prior.get(identity(p),{})
        points=dict(old.get('history',[]))
        for item in (old,p):
            if type(item.get('citations')) is int and item.get('citedOn'):
                day=(date.fromisoformat(item['citedOn'])-date(1970,1,1)).days
                points[day]=item['citations']
        if points:
            p['history']=[[k,n] for k,n in sorted(points.items()) if k>=max(points)-98]
