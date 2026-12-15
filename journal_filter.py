"""Restrict the historical archive to indexed journal versions."""
import re

ARTICLE_TYPES = {'journal article', 'research-article', 'review', 'review-article',
                 'brief-report', 'data-paper', 'methods-article', 'systematic review'}
EXCLUDED = {'preprint', 'published erratum', 'correction', 'editorial', 'abstract',
            'retracted publication', 'retraction of publication', 'comment', 'expression of concern',
            'withdrawn publication', 'retraction', 'meeting abstract', 'conference abstract'}
SERVERS = re.compile(r'rxiv|preprints?|research square|ssrn|wellcome open research preprint|authorea|researchgate|open science framework|osf\.io', re.I)
# Cold Spring Harbor also issues 10.1101/gr.* and 10.1101/gad.* for journal articles.
DOI = re.compile(r'^10\.(?:1101/\d|(?:64898|21203|2139|31219|31234|20944|35542|48550|5281)/)', re.I)

def journal_version(p, year=2025):
    kinds={kind.strip().lower() for kind in p.get('types',[])}
    return (p.get('published','').startswith(str(year)+'-')
            and p.get('id','').startswith(('MED:', 'PMC:'))
            and bool(p.get('journal','').strip())
            and bool(kinds & ARTICLE_TYPES) and not kinds & EXCLUDED
            and not SERVERS.search(p['journal'])
            and not DOI.search(p.get('doi',''))
            and not re.search(r'^(?:correction\b|erratum\b|retract(?:ed|ion)\b|corrigendum\b|editorial\b)',p.get('title',''),re.I))
