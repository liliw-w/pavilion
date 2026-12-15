"""Field relevance only. No journal, citation, authorship or paper-quality features."""
import re
import unicodedata

CUTOFF = 80.0
TOPICS = ['Perturbation Effects','Virtual Cells','Genetic Effects','Variant Interpretation',
          'Enhancer Regulation','Regulatory Networks','Cell-state Modeling','Representation Learning',
          'Foundation Models','Multi-omics Integration','Spatial Omics','Cellular Dynamics',
          'Single-cell Statistics']

# Features express a biological object, a research question, or a matching context.
TERMS = {
    'pertseq': r'perturb ?seq|crispr ?seq|crop seq|sceptre perturb|single cell (?:crispr|perturb)|crispr.{0,32}single cell',
    'intervention': r'(?:genetic|genomic|gene|drug|chemical|transcriptomic|cellular|crispr|combinatorial|pooled|single cell) perturb|perturbation (?:effect|response|screen|profil|data|model|predict|analysis|signature|induced|experiment)|perturbed genes|perturbing genes|crispr[ia]? (?:perturb|screen|interference|activation|knockdown)|gene (?:knockout|knockdown|silencing)',
    'virtual': r'virtual cells?\b|in silico perturb|counterfactual (?:cell|perturb)|cellular foundation model|perturbation prediction|perturbation response prediction',
    'response': r'gene effects?|perturbation effects?|transcriptom\w* (?:effect|response)|expression (?:change|response)|response to (?:genetic|drug|chemical|perturb)|perturbation response|differential response|drug response|cellular response|signaling response|treatment effects?|effect of (?:gene|perturb)',
    'cause': r'causal|counterfactual|mediat(?:ion|ed by)|effect estimation|estimating (?:gene |treatment )?effects|interventional',
    'heterogeneity': r'heterogen|cell to cell|response variability|variable response|context (?:specific|dependent)|state (?:specific|dependent)|individual (?:response|treatment)|donor|stimulation|stimulated|condition specific|differential (?:response|effect)',
    'predict': r'predict|forecast|generative|simulat\w* (?:cell|perturb)|counterfactual|in silico|virtual cell',
    'unseen': r'unseen|out of distribution|zero shot|generaliz|generalis|cross (?:cell|condition|donor)|held out|combinatorial',
    'program': r'(?:gene|biological|transcriptional|cell|regulatory|expression|molecular) programs?|regulators? (?:of|to) programs?|gene modules?|regulatory hierarch|gene regulatory connections',
    'trait': r'\btraits?\b|genetic association|gwas|disease risk|heritability|burden test|phenotypic variation',
    'molecular': r'transcriptom|gene expression|gene regulation|chromatin|epigenom|splicing|methylation|transcriptional|rna seq|genomic sequence|dna sequence|molecular phenotype',
    'context': r'cell types?|cell states?|cell specific|context specific|context dependent|tissue specific|condition specific|stimulat|ancestr|sex specific|cellular context|tissues|environment interaction',
    'qtl': r'\b(?:[a-z]{1,5}qtls?|(?:molecular|protein|expression|splicing|chromatin|methylation|transcript|metabolite|lipid|proteomic) (?:level |abundance )?(?:quantitative trait|qtls?))\b|allele specific (?:expression|chromatin|accessibility|binding)|genetic (?:effects?|regulation|control|architecture|determinants?) (?:of|on) (?:\w+ ){0,3}(?:expression|transcript|chromatin|splicing|protein|methylation)|genotype (?:by|dependent|resolved)|gene by (?:environment|treatment)',
    'mapping': r'fine map|colocali[sz]|association mapping|genetic mapping|qtl mapping|cis (?:effect|regulation|association|eqtl)|quantitative trait loc|mapping (?:genetic|molecular)|variant to gene',
    'variant': r'non ?coding (?:\w+ ){0,3}(?:variants?|mutations?|variation|snps?)|regulatory (?:genetic )?(?:variant|variation|mutation)|variant to (?:gene|function)|(?:variant|mutation)s? (?:in|on|affecting) (?:\w+ ){0,3}(?:chromatin|enhancer|promoter|gene expression)|massively parallel reporter|\bmpra\b|(?:variant|allelic) effects? on (?:chromatin|transcription|expression)|cis regulatory (?:variant|variation|mutation)|regulatory effects? of (?:genetic )?variant',
    'sequence':r'variant (?:effect|interpretation|prioritization)|sequence to (?:function|expression)|regulatory (?:code|grammar|sequence|dna)|dna sequence model|genomic language model|genome foundation model',
    'enhancer': r'\benhancers?\b|cis regulatory (?:element|interaction|grammar|logic|sequence)|promoter (?:activity|variant|mutation|regulation|interaction|architecture)|regulatory elements?',
    'link':r'enhancer (?:to )?(?:promoter|gene|target)|(?:gene|promoter) enhancer|target genes?|regulatory (?:link|interaction)|chromatin (?:contact|loop|interaction)|distal (?:regulation|regulatory|enhancer)|element gene|promoter capture',
    'network':r'gene regulatory networks?|\bgrns?\b|regulons?|transcriptional (?:network|regulatory network)|transcription factor (?:target|network)|regulatory (?:hierarch|circuit|dynamics|network inference)|gene regulatory connections|transcriptomic network inference|co expression network inference',
    'regulator':r'transcription factors?|regulators? (?:of|to)|gene regulatory|regulatory (?:program|effect|mechanism|relationship|architecture)|cis regulatory|transcriptional control',
    'cell':r'single (?:cell|nucle)|\bsc(?:rna|atac|multi|omic|seq)|\bsnrna|cite seq',
    'state':r'cell(?:ular)? states?|cell type|cell identit|cellular heterogeneity|cell cell (?:communication|interaction)|cell population|cell signaling',
    'statistics':r'differential (?:expression|abundance|analysis)|batch (?:effect|correction|integration)|deconvol|normalization|doublet|pseudobulk|sample size|statistical (?:inference|test|method)|variance (?:estimation|decomposition)|quality control|false discover|cell type (?:annotation|classification|identification|mapping|prediction)|cell annotation|imputation|clustering|power analysis|feature selection|label transfer|replicate aware|cross donor|cell segmentation|cell type specific',
    'dynamics':r'trajector|rna velocity|pseudotime|cell fate|cellular dynamics|lineage (?:tracing|inference)|state transition|cell dynamics|differentiation path',
    'foundation':r'foundation model|cell language model|single cell language|pretrained model|pre trained model',
    'multi':r'multi ?omic|multi ?modal|multiome|cross modal|joint embedding|data integration|integrat(?:ing|ion of) (?:\w+ ){0,3}single cell',
    'representation':r'representation learning|cell embedding|contrastive learning|self supervised|latent space|dimension(?:ality)? reduction|autoencoder|transformer|deep learning|graph neural|manifold learning',
    'spatial':r'spatial (?:transcriptom|multi ?omic|proteom|omic|gene expression|domain|neighbo|profiling|deconvol)|spatially resolved',
    'analysis':r'\b(?:algorithm|framework|computational|modeling|modelling|model for|inference|predicting|prediction|estimation|estimating|integration|alignment|detection|annotation|identification of cell|benchmark|toolkit|learning|method|pipeline|visualization|reconstruction|decomposition|classification|mapping|denoising|harmonization|software|statistics|statistical|probabilistic|bayesian|network inference)\w*',
    'tool':r'(?:we|here we) (?:present|propose|develop|introduce|implement|benchmark|design|provide|compare)\w* (?:\w+ ){0,9}(?:framework|method|approach|algorithm|model|tool|pipeline|package|strategy|benchmark|software)|our (?:method|model|framework|algorithm)',
    'application':r'biomarker|prognos|risk score|risk model|key genes|signature for|immune infiltration|diagnostic model|diagnosis of|survival prediction|drug repurposing|mendelian randomization|therapeutic targets?|cancer prognosis|bulk and single cell|single cell and bulk',
}
RX={k:re.compile(v) for k,v in TERMS.items()}

# These signals are local to Perturbation. Generic statistics, GWAS or
# mediation in isolation must not establish a perturbation study.
PT_SCREEN = re.compile(r'\b(?:perturbation(?:al)? (?:screens?|screening|assays?|experiments?|efficacy|efficiency|assignment)|(?:genetic|crispr[ia]?|pooled) (?:perturbational |knockout )?screens?|(?:incomplete|ineffective|combinatorial|multiplexed) perturbations?)\b')
PT_SIGNALS = {
    'inference': r'\b(?:statistical (?:inference|accuracy|tests?|testing|power|calibration)|hypothesis testing|effect sizes?|effect estimation|estimating (?:causal |perturbation |gene )?effects|false discovery|uncertainty quantification|confidence intervals?|randomization tests?|distributional (?:shifts?|effects?|responses?)|power analysis|sample size|experimental design|screen designs?|designing perturb seq|cell quota|perturbation (?:efficiency|efficacy|assignment)|(?:incomplete|ineffective) perturbations?|guide assignment|guide efficiency)\b',
    'mediation': r'\b(?:mediat(?:ing|or) genes?|mediating effects?|gene mediated|gene to gene effects?|trans effects?|causal genes?|gene to trait|genetic mediators?)\b',
    'human_genetics': r'\b(?:gwas(?:s|es)?|genome wide association|(?:[a-z]{1,5})?qtls?|quantitative trait loc\w*|complex traits?|genetic associations?)\b',
    'variation': r'\b(?:genetic backgrounds?|genotype dependent|genotype by (?:perturbation|treatment)|heterogeneous (?:effects?|responses?)|cell state dependent|between donor|interindividual variation|response distributions?|distributional (?:shifts?|effects?|responses?))\b',
    'interaction': r'\b(?:genetic interactions?|epistasis|epistatic effects?|combinatorial perturbations?|multiply perturbed cells|non additive effects?)\b',
}
PT_RX = {k:re.compile(v) for k,v in PT_SIGNALS.items()}


def normalize(s):
    return re.sub(r'[\W_]+',' ',unicodedata.normalize('NFKC',s.casefold())).strip()

def score(p, *, all_topics=False):
    t=normalize(p['title'])
    body=normalize(p['summary'])
    a={k for k,v in RX.items() if v.search(t)}
    abstract={k for k,v in RX.items() if v.search(body)}
    b=a|abstract
    seq=bool('pertseq' in b)
    if seq:b.add('cell')
    if 'pertseq' in a:a.add('cell')
    def has(keys):return bool(b.intersection(keys.split()))
    def title(keys):return bool(a.intersection(keys.split()))
    def degree(keys):
        if title(keys):return 40 if abstract.intersection(keys.split()) else 36
        return 34 if has(keys) else 0
    def task(keys):return 35 if title(keys) else 30 if has(keys) else 0
    # Each context contributes at most once. An incidental mention cannot qualify alone.
    def field(anchor,question,contexts,central):
        extra=sum(weight if title(keys) else round(.65*weight) for weight,keys in contexts if has(keys))
        if not central:
            anchor=min(20,anchor)
            question=min(15,question)
            extra=min(15,extra)
        if not anchor:question=extra=0
        return [anchor,question,extra]


    molecular=has('molecular cell spatial')
    # Keep the extra feature names distinct from the shared field vocabulary.
    if PT_SCREEN.search(t):a.add('screen')
    if PT_SCREEN.search(body):abstract.add('screen')
    b.update(a | abstract)
    if has('pertseq intervention screen'):
        a.update(k for k,v in PT_RX.items() if v.search(t))
        abstract.update(k for k,v in PT_RX.items() if v.search(body))
        b.update(a | abstract)
    # A background or interaction mentioned in an abstract can simply
    # describe a model system. Require explicit evidence about the response.
    if 'variation' in abstract and not title('variation heterogeneity') and not re.search(
            r'genotype (?:dependent|by)|heterogeneous (?:effects?|responses?)|cell state dependent|between donor|interindividual variation|response distributions?|distributional (?:shifts?|effects?|responses?)|(?:across|different|multiple) genetic backgrounds', body):
        abstract.discard('variation')
        b.discard('variation')
    if 'interaction' in abstract and not title('interaction analysis') and not re.search(
            r'epistasis|epistatic|combinatorial perturbations?|multiply perturbed|non additive effects?|(?:map|infer|predict|model|quantify|estimate)\w* genetic interactions?', body):
        abstract.discard('interaction')
        b.discard('interaction')
    genetics = has('human_genetics') and has('mediation program qtl') and (
        title('pertseq intervention screen') or
        (title('mediation human_genetics') and has('screen pertseq') and title('analysis cause mediation')))
    if genetics:
        b.add('genetic_link')
        if title('human_genetics'):a.add('genetic_link')
    # A screen alone is an assay, not evidence of an inference problem.
    # Extend the old rules only for explicit questions or linked genetic data.
    if has('inference variation interaction') and title('pertseq intervention screen'):
        b.add('design_context')
        if title('inference variation interaction'):a.add('design_context')
    if not (genetics or has('inference variation interaction') or
            title('heterogeneity cause mediation') or title('screen') and title('response program predict')):
        for flags in (a,abstract,b):
            flags.difference_update(('screen','mediation'))
    focused=title('response cause program regulator trait analysis intervention virtual pertseq heterogeneity')
    pt=title('pertseq virtual') or (has('pertseq intervention virtual') and focused and
        (seq or molecular or title('intervention')) and has('response cause predict heterogeneity program'))
    if title('response') and molecular and has('predict heterogeneity') and re.search('drug response|cellular response|signaling response',t):
        pt=True
    if not title('pertseq intervention virtual response') and not (title('cause program heterogeneity') or has('response') and title('predict') and not title('regulator enhancer network')):pt=False
    if ((title('pertseq screen intervention') and has('inference variation interaction')) or
            (title('screen') and has('heterogeneity response program cause predict mediation'))):
        pt=True
    if genetics or (has('screen pertseq') and title('inference variation interaction') and molecular):
        pt=True
    if title('application') and not title('pertseq intervention virtual screen'):pt=False
    if re.search(r'perturbation theory|mechanical perturbation|structural perturbation|perturbation of gait',t) and not seq:pt=False
    pt_anchor=degree('pertseq intervention virtual screen') or (34 if pt else 0)
    pt_question=task('response cause heterogeneity predict program virtual')
    if pt and has('pertseq screen intervention'):
        pt_question=max(pt_question,task('inference variation interaction genetic_link mediation'))
    if seq or title('intervention screen'):pt_question=max(pt_question,28)
    perturb=field(pt_anchor,pt_question,[
        (7,'heterogeneity context variation interaction'),
        (6,'cause unseen inference mediation'),
        (6,'program molecular genetic_link'),
        (6,'pertseq cell trait screen design_context') ],pt)
    pt_topic=1 if title('virtual predict') or has('virtual') and not title('cause response program') else 0

    genetic=has('qtl') and (title('qtl') or title('mapping context molecular trait') and has('mapping molecular'))
    genetic=genetic and bool(re.search(r'\b[a-z]{1,5}qtls?\b|molecular qtl|allele specific|genetic (?:effects?|regulation|control|architecture|determinants?) (?:of|on)|(?:expression|protein|splicing|chromatin|methylation|metabolite) quantitative trait',t+' '+body) or has('molecular') and title('qtl'))
    if title('application') and not title('mapping') and not (title('context') and title('qtl')):genetic=False
    variant=title('variant') or (has('variant sequence') and title('molecular mapping sequence enhancer trait') and has('molecular regulator'))
    enhancer=has('enhancer') and has('molecular regulator variant link') and (title('enhancer link') or title('molecular regulator') and has('link'))
    network=has('network') and (title('network program regulator') or title('molecular cell analysis') and has('regulator'))
    if seq and has('program regulator') and title('program regulator cause'):network=True
    if title('application') and not title('variant enhancer network'):variant=enhancer=network=False
    reg=[]
    for idx,active,anchor,question,support in [
        (2,genetic,'qtl','mapping context molecular', 'mapping trait'),
        (3,variant,'variant sequence','mapping molecular link regulator sequence','trait enhancer'),
        (4,enhancer,'enhancer','link regulator molecular','link variant'),
        (5,network,'network regulator','analysis program cause','program link cause')]:
        focus=degree(anchor)
        aim=task(question)
        if idx==5 and not title('network'):
            focus=min(focus,34)
            if not title('cause analysis'):aim=min(aim,30)
        if idx==4 and not has('link variant regulator'):aim=min(aim,22)
        if title(anchor):aim=max(aim,22)
        reg.append((field(focus,aim,[(8,support),(6,'molecular regulator'),(6,'context cell heterogeneity'),(5,'pertseq trait analysis cause')],active),idx))
    regulatory,reg_topic=max(reg,key=lambda r:sum(r[0]))

    sc_keys=['statistics','dynamics','foundation','multi','representation','spatial','state']
    sub=next((k for k in sc_keys if k in a),next((k for k in sc_keys if k in b),'state'))
    sc_topic=dict(zip(sc_keys,[12,11,8,9,7,10,6]))[sub]
    sc_target=title('statistics dynamics foundation representation multi spatial state')
    dedicated=title('statistics dynamics foundation representation') or title('analysis') and has('tool') or has('tool') and sc_target
    sc=has('cell spatial') and (title('cell spatial') or sc_target and has('tool')) and dedicated
    if title('application') and not title('statistics foundation representation dynamics'):sc=False
    if title('qtl pertseq intervention network variant enhancer') and not title('statistics foundation representation dynamics multi'):sc=False
    if re.search('pressure field|electrochemical|solar cell|photovoltaic|fuel cell|single cell raman|single cell mechanics',t):sc=False
    if not title('cell spatial') and not title('statistics foundation dynamics multi'):sc=False
    if title('application') and not has('tool'):sc=False
    if title('cell spatial') and not has('analysis tool') and not title('statistics dynamics'):sc=False
    single=field(degree('cell spatial'),task('statistics dynamics foundation multi representation state analysis'),[(8,'tool analysis'),(7,'statistics dynamics foundation representation'),(5,'state context multi spatial'),(5,'molecular')],sc)
    components=[perturb,regulatory,single]
    if re.match(r'(author correction|publisher correction|correction to|correction |retraction|erratum|corrigendum|retracted )',t):
        components=[[0,0,0] for _ in range(3)]
    scores=list(map(sum,components))
    primary=scores.index(max(scores))
    labels=[TOPICS[i] for i in (pt_topic,reg_topic,sc_topic)]
    return scores,primary,components,labels if all_topics else labels[primary]
