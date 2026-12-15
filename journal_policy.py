"""Apply journal cutoffs after computing the common paper score."""
import csv
import re
import unicodedata
from pathlib import Path
from priority import CUTOFF

def key(name):
    name=re.sub(r'^(?:pubmed|crossref):\s*','',name.strip(),flags=re.I)
    name=name.split(' | New')[0].split(' : ')[0]
    name=re.sub(r' \((Oxford, England|Weinheim, Baden-Wurttemberg, Germany|Bethesda, Md.)\)$','',name,flags=re.I)
    text=unicodedata.normalize('NFKD',name.lower().replace('&','and'))
    return re.sub(r'[^a-z0-9]','',text.encode('ascii','ignore').decode())

SPECIALISTS={key(name) for name in [
    'Biostatistics','Biometrics','Statistics in Medicine',
    'Journal of the American Statistical Association','JASA',
    'Journal of the Royal Statistical Society Series B','JRSS B','Journal of the Royal Statistical Society B',
    'Journal of the Royal Statistical Society Series B: Statistical Methodology',
    'Bioinformatics Advances','NAR Genomics and Bioinformatics','PLOS Computational Biology',
    'PLOS Genetics','Journal of Computational Biology']}
METRICS={}
with Path(__file__).with_name('journal-metrics.csv').open(encoding='utf-8-sig') as stream:
    for row in csv.DictReader(stream):
        if not row['2025 JIF']: continue
        for name in (row['Source'],row['JCR title']):
            if not name:continue
            k=key(name)
            jif=float(row['2025 JIF'])
            if METRICS.setdefault(k,jif)!=jif:raise ValueError(name)
            if key(row['Source']) in SPECIALISTS:SPECIALISTS.add(k)
METRICS['g3']=METRICS['g3genesgenomesgenetics']

ROOT = Path(__file__).resolve().parent
FIELDS = ('Perturbation', 'Regulatory Genomics', 'Single-cell')


def registry():
    names = {}
    with (ROOT / 'docs' / 'core-journals.csv').open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        if not any(row[f] == '1' for f in FIELDS) or any(row[f] not in ('0','1') for f in FIELDS):
            raise ValueError(row)
        for name in [row['Journal'], *filter(None, row['Aliases'].split('|'))]:
            if names.setdefault(key(name), row) is not row:
                raise ValueError('Ambiguous journal name ' + name)
    return rows, names


_, CORE = registry()


def policy(source, preprint, primary):
    # A journal must qualify in the same field used for the paper's tab.
    if primary not in range(len(FIELDS)):
        raise ValueError(primary)
    if preprint:return None,CUTOFF,'Preprint'
    k=key(source)
    jif=METRICS.get(k)
    entry=CORE.get(k)
    if entry is None or entry[FIELDS[primary]]!='1':
        return jif,None,'Outside core journals'
    if k in SPECIALISTS:return jif,CUTOFF,'Specialist'
    if jif is None:return None,90,'Unverified JIF'
    if jif<3:return jif,None,'JIF below 3'
    if jif<5:return jif,85,'JIF 3 to <5'
    return jif,CUTOFF,'JIF 5 or higher'
