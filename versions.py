"""Link preprints to publications within the local corpus, without a network call."""
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from journal_filter import DOI, SERVERS
from priority import normalize


def is_preprint(p):
    doi = p.get('doi') or re.sub(r'^https?://(?:dx\.)?doi\.org/', '',p['url'])
    return bool(p.get('id','').startswith('PPR:') or SERVERS.search(p['source'])
                or DOI.search(doi) or re.search(r'//(?:www\.)?(?:arxiv|biorxiv|medrxiv)\.org/',p['url']))


def tokens(title):
    # Plural QTL acronyms do not distinguish different studies.
    return re.sub(r'\b([a-z]{0,5}qtl)s\b',r'\1',normalize(title)).split()


def strong_overlap(a,b):
    def shingles(text):
        words=normalize(text).split()
        return set(zip(words,words[1:],words[2:],words[3:]))
    left,right=shingles(a),shingles(b)
    smaller=min(len(left),len(right))
    return smaller>=40 and len(left & right)>=max(30,.42*smaller)


def link_versions(groups):
    """Yield only unambiguous preprint → journal pairs.

    Groups already share an identifier or exact normalized title. Near matches
    need both a similar title and substantial verbatim abstract evidence.
    """
    index=defaultdict(set)
    exact=defaultdict(set)
    articles={}
    drafts={}
    for gid,rows in groups.items():
        formal=[p for p in rows if not is_preprint(p)]
        if not formal:
            drafts[gid]=max(rows,key=lambda p:len(p['summary']))
            continue
        article=max(formal,key=lambda p:len(p['summary']))
        articles[gid]=article
        words=tokens(article['title'])
        if len(words)>=6:
            exact[' '.join(words)].add(gid)
        for token in set(words):
            if len(token)>=4:index[token].add(gid)
    for i,p in drafts.items():
        words=tokens(p['title'])
        title=' '.join(words)
        if len(words)<6:continue
        direct=exact.get(title,set())
        if direct:
            if len(direct)==1:yield i,next(iter(direct)),'Normalized title'
            continue
        if not p['summary']:continue
        hits=Counter()
        for token in set(words):
            if 0<len(index.get(token,()))<=400:hits.update(index[token])
        matches=[]
        for j,n in hits.items():
            if n<3:continue
            article=articles[j]
            other=' '.join(tokens(article['title']))
            matcher=SequenceMatcher(None,title,other,autojunk=False)
            if matcher.quick_ratio()<.78 or matcher.ratio()<.78:continue
            if strong_overlap(p['summary'],article['summary']):matches.append(j)
        if len(matches)==1:yield i,matches[0],'Title and abstract'
