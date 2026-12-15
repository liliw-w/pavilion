"""Discover mature journal work in the screened archive without inventing editorial ratings."""
from datetime import date
import math
import re
from collections import Counter
from sources import epmc,clean
from integrity import identifier,status

def impact_score(relevance,cites,age):
    cites=max(1,cites)
    return round(.4*relevance+30*min(1,math.log10(cites)/3.5)+30*min(1,math.log10(cites/age)/2.7),1)


def candidates(pool,existing,today):
    known={p['doi'].lower() for p in existing}
    by_doi={}
    for p in pool:
        if p['preprint'] or not p['eligible'] or p.get('alert') or p.get('blocked') or p['titleOnly']:continue
        k=identifier(p)
        age=(today-date.fromisoformat(p['date'])).days/365.2425
        cites=p.get('citations',0)
        if not k or k in known or age<3 or cites<300 or p['priority']<90:continue
        if cites/age<60 or not re.fullmatch(r'10\.[0-9]+/[-._;()/a-z0-9]+',k):continue
        # Separate measured citation signals from the original editorial assessments.
        score=impact_score(p['priority'],cites,age)
        if score>=90:by_doi[k]=(score,p)
    return by_doi

def discover(pool,existing,today,lookup=epmc):
    choices=candidates(pool,existing,today)
    ids=sorted(choices)
    records={}
    for i in range(0,len(ids),18):
        query='SRC:MED AND ('+' OR '.join('DOI:"'+k+'"' for k in ids[i:i+18])+')'
        for q in lookup(query,60):
            k=q.get('doi','').lower()
            if k in choices and q.get('pmid','').isdigit():records[k]=q
    print('Foundation candidates',len(ids),'verified',len(records))
    additions=[]
    for k,q in records.items():
        kinds={v.lower() for v in q.get('pubTypeList',{}).get('pubType',[])}
        if status(q) or kinds & {'review','systematic review','editorial','comment','published erratum','retraction of publication'}:continue
        score,p=choices[k]
        author=clean(q.get('authorString','')).split(',')[0]
        if not author:continue
        additions.append(dict(doi=k,dir=p['dir'],title=p['t'],year=int(p['date'][:4]),venue=p['venue'],
            author=author+(' et al.' if ',' in q['authorString'] else ''),pmid=q['pmid'],
            cites=int(q.get('citedByCount',0)),name=p['subtopic'],contribution=p['summary'],
            impact=f"By {p['citedOn']}, this work on {p['subtopic']} had received {p['citations']:,} citations in OpenAlex.",
            score=score,relevance=p['priority'],automatic=True,role='Archive selection',notice='',date=p['date'],
            citations=p['citations'],citedOn=p['citedOn'],history=p.get('history',[])))
    return additions

def rank(pool):
    pool=list(pool)
    for p in pool:
        if p.get('automatic') and 'relevance' in p:
            age=max(1,(date.fromisoformat(p['citedOn'])-date.fromisoformat(p['date'])).days/365.2425)
            p['score']=impact_score(p['relevance'],p['citations'],age)
    counts=Counter()
    active=[];rest=[]
    for p in sorted(pool,key=lambda p:(-p['score'],-p['cites'],p['doi'])):
        d=p['dir']
        if p.get('automatic'):
            age=max(1,(date.fromisoformat(p['citedOn'])-date.fromisoformat(p['date'])).days/365.2425)
            p['belowThreshold']=p['score']<90 or p.get('citations',0)<300 or p.get('citations',0)/age<60
        if p.get('belowThreshold') or p.get('blocked') or p.get('alert')=='Expression of concern' or counts[d]>=50:
            p.update(retired=True,rank=None)
            rest.append(p)
        else:
            counts[d]+=1
            p.pop('retired',None)
            p['rank']=counts[d]
            active.append(p)
    for i,p in enumerate(active+rest,1):p['global']=i
    return active+rest

# Concise notes for the first reviewed intake. Future entries retain archive excerpts.
NOTES={
 '10.1038/s41587-023-01767-y':('Bridge integration','Used a multiomic reference to connect single-cell datasets measured with different assays.','A shared reference lets researchers compare cells even when the original assays measure different molecules.'),
 '10.1038/s41467-023-36796-3':('GraphST','Combined spatial proximity and expression with graph contrastive learning.','The same representation supports tissue domain detection, integration across samples and cell-type deconvolution.'),
 '10.1038/s41588-021-00913-z':('eQTLGen','Mapped local and distant genetic effects on blood gene expression at population scale.','The resource connects trait-associated loci and polygenic scores to downstream expression changes.'),
 '10.1038/s41587-021-00830-w':('RCTD','Estimated mixtures of cell types in spatial spots using single-cell reference profiles.','The model separates cell composition from measurement differences across platforms.'),
 '10.1038/s41592-023-01938-4':('SCENIC+','Linked transcription factors, candidate enhancers and target genes using expression and chromatin accessibility.','These networks suggest which regulatory elements to test when a cell changes state.'),
 '10.1038/s41592-021-01358-2':('Squidpy','Integrated image features and spatial molecular measurements in a Python analysis framework.','Its neighborhood analyses connect tissue structure with molecular variation between nearby cells.'),
 '10.1038/s41592-021-01336-8':('Atlas integration benchmark','Benchmarked single-cell data integration across datasets and preprocessing choices.','Evaluating both batch removal and biological conservation helps detect overcorrection.'),
 '10.1038/s41592-021-01264-7':('Tangram','Aligned single-cell and single-nucleus profiles to spatial expression measurements.','The alignment supports mapping cell types and estimating expression of genes outside a spatial panel.'),
 '10.1186/s13059-019-1850-9':('Batch correction benchmark','Compared strategies for removing batch effects in single-cell RNA sequencing.','The comparisons help researchers evaluate how methods preserve cell populations across experiments.')
}

def combine(existing,additions):
    by_doi={p['doi'].lower():p for p in existing}
    for p in additions:
        k=p['doi'].lower()
        if k in NOTES:p['name'],p['contribution'],p['impact']=NOTES[k]
        by_doi[k]=p
    return rank(by_doi.values())
