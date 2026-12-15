"""Incremental Pages builds. Run from the repository root."""
import argparse, html, json, re, sys, time
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from sources import europe, arxiv, epmc, keys
from priority import score, TOPICS, CUTOFF
from versions import link_versions, is_preprint
from journal_policy import policy, registry, key, CORE, FIELDS
import hybrid
import citations
import classics, integrity, embeddings

PAGE=Path('docs/index.html')
GUIDE=json.loads(Path('guidance.json').read_text())

def read(doc,name):
    return json.loads(re.search('^const '+name+'=(.*);$',doc,re.M)[1])

def put(doc,name,obj):
    value=json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')
    doc,n=re.subn('^const '+name+'=.*;$',lambda m:'const '+name+'='+value+';',doc,flags=re.M)
    assert n==1,name
    return doc

def annual(doc,today):
    papers=read(doc,'foundations')
    found={}
    for i in range(0,len(papers),12):
        ids=[p['pmid'] for p in papers[i:i+12]]
        query='SRC:MED AND ('+' OR '.join('EXT_ID:'+v for v in ids)+')'
        for rec in epmc(query,30):found[rec['pmid']]=rec
        time.sleep(.5)
    for p in papers:
        q=found[p['pmid']]
        if p['doi'].casefold()!=q['doi'].casefold():raise ValueError(p['name'])
        notice=integrity.status(q)
        if notice:integrity.apply([p],{p['doi'].lower():notice})
        for c in q.get('commentCorrectionList',{}).get('commentCorrection',[]):
            if c.get('type')=='Erratum in':
                correction=c.get('id',p['pmid'])
                if correction.isdigit():p['notice']='https://pubmed.ncbi.nlm.nih.gov/'+correction+'/'
        p['cites']=int(q['citedByCount'])
        if not p.get('automatic'):p['score']=sum(n*w for n,w in zip(p['dims'],(3,3,4)))
    pool=read(doc,'papers')+read(doc,'pastPapers')
    additions=classics.discover(pool,papers,today,epmc)
    papers=classics.combine(papers,additions)
    print('Verified and ranked',len(papers),'publications, including',len(additions),'new candidates')
    return put(put(doc,'foundations',papers),'edition',today.year)


def issue(today):
    # Most recent completed Monday-Sunday window.
    end=today-timedelta(days=today.weekday()+1)
    return end-timedelta(days=6),end

def group_versions(existing,incoming):
    groups={}
    lookup={}
    for row in [*existing,*incoming]:
        identifiers=set(keys(row))
        if 'old' in row:
            for v in row['old']['versions']:identifiers.update(keys(v))
        if not identifiers:continue
        linked={lookup[k] for k in identifiers if k in lookup}
        gid=min(linked) if linked else len(lookup)
        group=groups.setdefault(gid,[])
        for other in linked-{gid}:
            for rec in groups.pop(other):
                for k in rec['keys']:lookup[k]=gid
                group.append(rec)
        row['keys']=identifiers
        group.append(row)
        for k in identifiers:lookup[k]=gid
    for draft,article,_ in list(link_versions(groups)):
        groups[article].extend(groups.pop(draft))
    return groups.values()

def refresh(doc,items,start,end):
    papers=read(doc,'papers')
    # Evaluate notices even for rows whose original screening score is reused.
    notices={integrity.identifier(r):r.get('alert') or integrity.status(r) for r in items
             if (r.get('alert') or integrity.status(r)) and integrity.identifier(r)}
    integrity.apply(papers,notices)
    items=[r for r in items if (r.get('alert') or integrity.status(r)) not in ('Withdrawn','Retracted')]
    old=[dict(old=p,date=p['date'],title=p['t'],source=p['venue'],url=p['url'],
              id='PPR:' if p['preprint'] else '',summary=p['summary']) for p in papers]
    next_id=1+max(i for p in papers for i in [p['i'],*p['merged']])
    done=[]
    pending=[]
    for rows in group_versions(old,items):
        previous=[r['old'] for r in rows if 'old' in r]
        journals=[r for r in rows if not is_preprint(r)]
        pool=journals or rows
        published=bool(journals)
        archived=next((r['old'] for r in pool if 'old' in r),None)
        draft_links={}
        for p in previous:
            for v in p['versions']:draft_links[v['url']]=v
        if published:
            already={k for r in pool for k in keys(r) if not k.startswith('t:')}
            for r in rows:
                if is_preprint(r) and not already.intersection(keys(r)):
                    draft_links[r['url']]=dict(url=r['url'],title=r['title'],date=r['date'],venue=r['source'],reason='Linked version')
        links=[]
        seen=set()
        for v in draft_links.values():
            tokens=set(keys(v))
            if not tokens&seen:links.append(v)
            seen.update(tokens)
        ids=sorted({x for r in previous for x in [r['i'],*r['merged']]})
        if archived and not (archived['titleOnly'] and any(r['summary'] for r in pool if 'old' not in r)):
            archived.update(merged=[i for i in ids if i!=archived['i']],versions=links)
            done.append(archived)
            continue
        row=max((r for r in pool if 'old' not in r),key=lambda r:len(r['summary']))
        kw,_,_,topics=score(row,all_topics=True)
        if not ids and (max(kw)+100<=2*CUTOFF or published and key(row['source']) not in CORE):continue
        pending.append((row,min(r['date'] for r in pool),not published,kw,topics,ids,links))
    if pending:
        semantic=hybrid.semantic([(r['title'],r['summary']) for r,*_ in pending])
        for (row,day,preprint,kw,topics,ids,links),(sem,match,_) in zip(pending,semantic):
            s=hybrid.blend(kw,sem)
            best=max(s)
            d=s.index(best)
            jif,minimum,rule=policy(row['source'],preprint,d)
            eligible=minimum is not None and best>minimum
            if not ids and not eligible:continue
            i=ids[0] if ids else next_id
            if not ids:next_id+=1
            topic=topics[d]
            summary=row['summary']
            if len(summary)>420:summary=summary[:416].rsplit(' ',1)[0]+'…'
            done.append(dict(i=i,priority=best,kw=kw,sem=sem,match=match,titleOnly=not summary,
                versions=links,merged=ids[1:],preprint=preprint,jif=jif,minimum=minimum,rule=rule,
                t=row['title'],date=day,url=row['url'],venue=row['source'],name='Summary',s=s,tags=[topic],
                summary=summary or 'No indexed abstract available.',why=GUIDE[TOPICS.index(topic)],dir=d,
                subtopic=topic,issue=end.isoformat(),eligible=eligible))
    # Preserve alerts when a previously title-only record is enriched.
    for p in papers:
        if p.get('alert') and integrity.identifier(p):
            notices.setdefault(integrity.identifier(p),p['alert'])
    integrity.apply(done,notices)
    new_ids=[i for p in done for i in [p['i'],*p['merged']]]
    assert len(set(new_ids))==len(new_ids)
    assert {p['i'] for p in papers}<=set(new_ids)
    doc=put(put(put(doc,'papers',done),'issueStart',str(start)),'issueEnd',str(end))
    print('Window',start,end,'screened',len(items),'encoded',len(pending),'weekly',sum(p['eligible'] and not p.get('blocked') and str(start)<=p['date']<=str(end) for p in done))
    return set_core_ids(doc)

def set_core_ids(doc):
    rows = read(doc,'papers') + read(doc,'pastPapers')
    core = []
    names = {}
    for paper in rows:
        journal = CORE.get(key(paper['venue']))
        if not paper['preprint'] and journal and journal[FIELDS[paper['dir']]] == '1':
            core.append(paper['i'])
            names[paper['venue']] = journal['Journal']
    doc = put(doc, 'journalNames', dict(sorted(names.items())))
    doc=re.sub('^const coreIds=.*;$','const coreIds=new Set('+json.dumps(sorted(core))+');',doc,flags=re.M)
    return doc

def journal_page(doc):
    rows,names=registry()
    counts=Counter()
    all_rows=read(doc,'papers')+read(doc,'pastPapers')
    years=sorted({p['date'][:4] for p in all_rows},reverse=True)
    for p in all_rows:
        if p['preprint'] or not p['eligible'] or p.get('blocked'):continue
        counts[names[key(p['venue'])]['Journal'],FIELDS[p['dir']],p['date'][:4]]+=1
    body=[]
    for r in rows:
        cells=[]
        for f in FIELDS:
            values=[counts[r['Journal'],f,y] for y in years]
            cells.append(f'<td data-values="{",".join(map(str,values))}">{sum(values)}</td>' if r[f]=='1' else '<td>—</td>')
        body.append('<tr><th>'+html.escape(r['Journal'])+'</th>'+''.join(cells)+'<td>'+html.escape(r['Focus'])+'</td></tr>')
    template=Path('core-template.html').read_text().replace('<!--rows-->','\n'.join(body))
    return template.replace('<!--years-->',''.join('<option>'+y+'</option>' for y in years))

def update_citations(doc, today, prior, counts=None, foundation_records=None):
    names = ('papers', 'pastPapers')
    groups = [read(doc, name) for name in names]
    previous = {citations.doi(p['url']):dict(citations=p['citations'], citedOn=p['citedOn'])
                for name in names for p in read(prior, name)
                if 'citations' in p and citations.doi(p['url'])}
    if counts is None:
        counts = citations.collect(groups[0] + groups[1])
    if len(counts) < len(previous)*0.9:
        print('::warning::Partial OpenAlex coverage. Keeping dated counts for missing works.')
    for name, group in zip(names, groups):
        citations.apply(group, counts, today, previous)
        citations.snapshots(group,read(prior,name))
        doc = put(doc, name, group)
    classics = read(doc, 'foundations')
    citations.refresh_foundations(classics, today, foundation_records)
    citations.snapshots(classics,read(prior,'foundations'))
    return put(doc, 'foundations', classics)


def weekly(doc,today,preview=False):
    start,end=issue(today)
    last=date.fromisoformat(read(doc,'issueEnd'))
    if preview and end<last:
        end=last
        start=date.fromisoformat(read(doc,'issueStart'))
    if end<last:raise ValueError('Refusing to roll back a published issue')
    since=min(last-timedelta(days=14),start-timedelta(days=14))
    items=list(europe(str(since),str(end)))
    if not items:raise ValueError('Empty Europe PMC response')
    try:
        items.extend(arxiv(str(since),str(end)))
    except Exception as error:
        print('::warning::arXiv unavailable, retry with the rolling overlap next week.',type(error).__name__)
    items=[r for r in items if r['title'] and str(since)<=r['date']<=str(end)]
    return update_citations(refresh(doc,items,start,end), today, doc)

def backfill_window(today,issue_end):
    # Scan to the most recent completed issue. Never advance the weekly issue here.
    first=date(today.year-1,1,1) if today.month==1 else issue_end-timedelta(days=89)
    return max(date(2026,1,1),first),issue_end


def backfill(doc,today):
    start=date.fromisoformat(read(doc,'issueStart'))
    end=date.fromisoformat(read(doc,'issueEnd'))
    cursor,limit=backfill_window(today,end)
    periods=[]
    while cursor<=limit:
        until=min(limit,cursor+timedelta(days=30))
        periods.append((str(cursor),str(until)))
        cursor=until+timedelta(days=1)

    def collect(period):
        items=list(europe(*period))
        if not items:raise ValueError('Empty historical interval')
        return items

    # Parallelize independent months. Score once so an early draft and a later
    # journal record are resolved together before assigning a persistent ID.
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for period,items in zip(periods,pool.map(collect,periods)):
            rows.extend(r for r in items if r['title'] and period[0]<=r['date']<=period[1])
    if not periods:return doc
    rows.extend(r for r in arxiv(periods[0][0],periods[-1][1])
                if r['title'] and periods[0][0]<=r['date']<=periods[-1][1])
    return update_citations(refresh(doc,rows,start,end),today,doc)


def audit(doc):
    groups={name:read(doc,name) for name in ('papers','pastPapers','foundations')}
    rows=sum(groups.values(),[])
    found=integrity.openalex(rows)
    extra=integrity.audit(rows)
    found.update({k:v for k,v in extra.items() if v and not found.get(k)})
    for name,group in groups.items():
        integrity.apply(group,found)
        if name=='foundations':group=classics.rank(group)
        doc=put(doc,name,group)
    return doc


def validate(doc):
    start = date.fromisoformat(read(doc, 'issueStart'))
    end = date.fromisoformat(read(doc, 'issueEnd'))
    if start.weekday() != 0 or end - start != timedelta(days=6):
        raise ValueError('A published issue must span Monday through Sunday')
    past=read(doc,'pastPapers')
    assert all(p['eligible'] and not p['preprint'] and p['date'][:4]<'2026' and p['i']<0 for p in past)
    a=read(doc,'papers')+past
    assert len(a)>=3200 and len(read(doc,'foundations'))>=100
    assert len({p['i'] for p in a})==len(a)
    assert read(doc,'semanticQueries')==hybrid.QUERIES
    for p in read(doc,'foundations'):
        if 'citations' in p:
            assert type(p['citations']) is int and p['citations']>=0
            assert date.fromisoformat(p['date'])<=date.fromisoformat(p['citedOn'])
    for p in a:
        if 'citations' in p:
            assert type(p['citations']) is int and p['citations'] >= 0
            date.fromisoformat(p['citedOn'])
        assert p['s']==hybrid.blend(p['kw'],p['sem'])
        assert p['priority']==max(p['s'])==p['s'][p['dir']]
        assert p['eligible']==(p['minimum'] is not None and p['priority']>p['minimum'])
        assert all(v['url'].startswith(('https://','http://')) for v in [p,*p['versions']])
    assert not re.search(r'/Users/|github_pat_|gho_[A-Za-z0-9]{20}|BEGIN .*PRIVATE KEY',doc)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['weekly','annual','backfill','audit','check'])
    ap.add_argument('--preview',action='store_true')
    args=ap.parse_args()
    today=datetime.now(ZoneInfo('America/New_York')).date()
    doc=PAGE.read_text()
    if args.mode=='weekly':doc=weekly(doc,today,args.preview)
    if args.mode=='annual':doc=annual(doc,today)
    if args.mode=='audit':doc=audit(doc)
    if args.mode=='backfill':doc=backfill(doc,today)
    validate(doc)
    if args.mode!='check' and not args.preview:
        doc=embeddings.build(doc)
        Path('docs/core-journals.html').write_text(journal_page(doc))
        PAGE.write_text(doc)
