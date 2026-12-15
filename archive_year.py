"""Append a complete journal-only year from Europe PMC. Never renumber existing papers."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
import re
from zoneinfo import ZoneInfo

import citations
import embeddings
import hybrid
import update
from archive_fetch import CACHE, fetch_year, jobs
from journal_filter import journal_version
from journal_policy import CORE, key, policy
from priority import CUTOFF, TOPICS, score
from sources import clean, keys
from versions import is_preprint


def load_year(year, folder):
    records = {}
    for name, start, end in jobs(year):
        path = folder / f'{start}-{name}.json'
        batch = json.loads(path.read_text())
        assert batch['hits'] == len({p['id'] for p in batch['articles']}), path
        for p in batch['articles']:
            if not journal_version(p, year) or not p.get('title') or is_preprint(p):
                continue
            assert start <= p['published'] <= end
            record = dict(p, date=p['published'], title=clean(p['title']), summary=clean(p.get('summary')))
            records[p['id']] = record
    return list(records.values())


def excerpt(s):
    s = re.sub(r'^(?:abstract|background|motivation|summary|introduction|objectives?)\s*:?\s*','',s,flags=re.I)
    sentences = re.split(r'(?<=[.!?])(?<!\bMr\.)(?<!\bDr\.)(?<!\bMs\.)\s+(?=[A-Z])',s)
    target = next((v for v in sentences if re.search(r'\b(?:we (?:propose|develop|present|introduce|investigate|show|demonstrate|report|use|analyze|identify|provide|describe)|here,? we)\b',v,re.I)),sentences[0])
    return target if len(target)<=420 else target[:416].rsplit(' ',1)[0]+'…'


def select(year, rows):
    groups = list(update.group_versions([], rows))
    candidates = []
    for group in groups:
        row = max(group,key=lambda p:(len(p['summary']),len(p['title'])))
        if key(row['source']) not in CORE:
            continue
        kw, _, _, topics = score(row, all_topics=True)
        if max(kw)+100 <= 2*CUTOFF:
            continue
        day = min(p['date'] for p in group)
        candidates.append((row, day, kw, topics))
    print('Journal records',len(rows),'unique',len(groups),'semantic candidates',len(candidates),flush=True)
    values = hybrid.semantic([(p['title'],p['summary']) for p,*_ in candidates])
    assert len(values)==len(candidates)
    result = []
    for (p, day, kw, labels), (sem, match, _) in zip(candidates,values):
        scores = hybrid.blend(kw, sem)
        best = max(scores)
        direction = scores.index(best)
        jif, minimum, rule = policy(p['source'],False,direction)
        if minimum is None or best<=minimum:
            continue
        topic = labels[direction]
        dt = date.fromisoformat(day)
        result.append(dict(priority=best,kw=kw,sem=sem,match=match,titleOnly=not p['summary'],
            versions=[],merged=[],preprint=False,jif=jif,minimum=minimum,rule=rule,t=p['title'],
            date=day,url=p['url'],venue=p['source'],name='Summary',s=scores,tags=[topic],
            summary=excerpt(p['summary']) or 'No indexed abstract available.',
            why=update.GUIDE[TOPICS.index(topic)],dir=direction,subtopic=topic,
            issue=str(dt+timedelta(days=(5-dt.weekday())%7)),eligible=True))
    print(year, 'selected',len(result),Counter(p['dir'] for p in result),flush=True)
    return result


def append_year(doc, year, rows):
    history = update.read(doc,'pastPapers')
    if any(int(p['date'][:4])==year for p in history):
        raise ValueError('Year already included')
    existing = update.read(doc,'papers') + history
    used = {k for p in existing for k in keys(dict(title=p['t'],url=p['url']))}
    added = []
    for p in sorted(rows,key=lambda p:(p['date'],p['url'])):
        identifiers = set(keys(dict(title=p['t'],url=p['url'])))
        if used & identifiers:
            print('Already represented',p['url'])
            continue
        used.update(identifiers)
        p['i'] = -(year*1000000 + len(added)+1)
        added.append(p)
    assert added and len(added)<1000000
    ids = {n for p in existing for n in [p['i'],*p['merged']]}
    assert not ids.intersection(p['i'] for p in added)
    doc = update.put(doc,'pastPapers',history+added)
    return update.set_core_ids(doc)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('year',type=int)
    year=parser.parse_args().year
    if not 1900<=year<=2025:
        parser.error('Expected a historical year through 2025')
    if any(p['date'].startswith(str(year)+'-') for p in update.read(update.PAGE.read_text(),'pastPapers')):
        parser.error('Year already included')
    fetch_year(year)
    rows = select(year, load_year(year,CACHE/f'journals-{year}'))
    counts = citations.collect(rows)
    citations.apply(rows, counts, datetime.now(ZoneInfo('America/New_York')).date(), {})
    citations.snapshots(rows,[])
    page=append_year(update.PAGE.read_text(),year,rows)
    update.validate(page)
    report=update.journal_page(page)
    update.PAGE.write_text(embeddings.build(page))
    update.Path('docs/core-journals.html').write_text(report)
