"""Build an English, crawlable, dependency-free GitHub Pages research website."""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'dist'
CONFIG = json.loads((ROOT / 'data/site.json').read_text(encoding='utf-8'))
TOPICS = {
    'requirements': ('Requirements formalization', 'From engineering documents to explicit design constraints.'),
    'optimization': ('Architecture synthesis', 'Selecting and connecting hardware under engineering constraints.'),
    'verification': ('Dynamic verification', 'Assessing how hardware choices affect closed-loop performance.'),
}
TYPES = {'journal': 'Journal article', 'conference': 'Conference paper', 'abstract': 'Conference abstract'}
STATUSES = {'published': 'Published', 'accepted': 'Accepted manuscript', 'manuscript': 'Author manuscript'}
ALL_PAPERS: list[dict] = []
PAPERS: list[dict] = []
PRODUCTION = False
BASE = CONFIG['site_url'].rstrip('/')


def e(value):
    return html.escape(str(value if value is not None else ''), quote=True)


def url(path=''):
    return BASE + '/' + path.lstrip('/')


def local(path=''):
    # Supports both a user Pages domain and a project Pages base path.
    prefix = urlsplit(BASE).path.rstrip('/')
    return prefix + '/' + path.lstrip('/')


def analytics_id():
    value = CONFIG.get('analytics', {}).get('google_measurement_id', '')
    if not isinstance(value, str) or (value and not re.fullmatch(r'G-[A-Z0-9]+', value)):
        raise ValueError('analytics.google_measurement_id must be empty or a GA4 ID such as G-XXXXXXXXXX.')
    return value if PRODUCTION else ''


def analytics_script():
    measurement_id = analytics_id()
    if not measurement_id:
        return ''
    origin = urlsplit(CONFIG['site_url'])
    return (f'<script src="{local("assets/analytics.js")}" defer '
            f'data-measurement-id="{e(measurement_id)}" '
            f'data-site-origin="{e(origin.scheme + "://" + origin.netloc)}"></script>')


def analytics_controls():
    if not analytics_id():
        return ''
    return f'''<section class="analytics-consent" id="analytics-consent" aria-labelledby="analytics-consent-title" hidden>
<div class="container"><h2 id="analytics-consent-title">Help improve this research website</h2>
<p>With your permission, Google Analytics uses cookies to measure visits and interactions such as PDF download clicks. You can use the whole site without analytics and change your choice using Analytics preferences in the footer. <a href="{local('rights/')}#website-privacy">Privacy details</a>.</p>
<div class="actions"><button class="button secondary" type="button" data-analytics-choice="denied">Decline analytics</button><button class="button secondary" type="button" data-analytics-choice="granted">Allow analytics</button><button class="text-button" type="button" data-analytics-close hidden>Keep current choice</button></div></div></section>'''


def external(target, label, cls=''):
    if not target:
        return ''
    if urlsplit(target).scheme not in ('https', 'http', 'mailto'):
        raise ValueError(f'Unsupported URL: {target}')
    return f'<a href="{e(target)}"{f" class={chr(34)}{e(cls)}{chr(34)}" if cls else ""}>{label}</a>'


def paper_path(p):
    return f"papers/{p['id']}/"


def label_type(p):
    return TYPES[p['type']]


def status_badge(p):
    return '<span class="tag neutral">' + STATUSES[p['publication_status']] + '</span>' if p['publication_status'] != 'published' else ''


def publication_date(p):
    return str(p.get('publication_date') or p['year'])


def citation(p):
    authors = ', '.join(p['authors'])
    parts = [f"{authors} ({p['year']}). {p['title']}.", p['venue']]
    volume = str(p.get('volume') or '')
    issue = str(p.get('issue') or '')
    if volume:
        parts[-1] += f', {volume}' + (f'({issue})' if issue else '')
    elif issue:
        parts[-1] += f', no. {issue}'
    if p.get('pages'):
        parts[-1] += f", pp. {p['pages']}"
    parts[-1] += '.'
    if p['publication_status'] == 'accepted':
        parts.append('Accepted manuscript.')
    elif p['publication_status'] == 'manuscript':
        parts.append('Author manuscript; final publication details pending.')
    if p.get('doi'):
        parts.append('https://doi.org/' + p['doi'])
    elif p['publication_status'] == 'manuscript':
        parts.append(url(paper_path(p)))
    elif p.get('original_url'):
        parts.append(p['original_url'])
    if p.get('publication_language', p.get('language')) == 'ru':
        parts.append('(In Russian.)')
    return ' '.join(parts)


def bib_escape(value):
    text = str(value)
    for old, new in [('\\', r'\textbackslash{}'), ('&', r'\&'), ('%', r'\%'), ('_', r'\_'), ('#', r'\#')]:
        text = text.replace(old, new)
    return text


def bibtex(p):
    typ = 'unpublished' if p['publication_status'] != 'published' else ('article' if p['type'] == 'journal' else 'inproceedings')
    fields = [('author', ' and '.join(p['authors'])), ('title', '{' + p['title'] + '}'), ('year', str(p['year']))]
    if typ != 'unpublished':
        fields.append(('journal' if typ == 'article' else 'booktitle', p['venue']))
    for key in ['volume', 'issue', 'pages', 'doi']:
        if p.get(key):
            value = str(p[key])
            if key == 'pages':
                value = re.sub(r'[\u2013\u2014-]+', '--', value)
            fields.append(('number' if key == 'issue' else key, value))
    if p.get('doi') or p.get('original_url') or p['publication_status'] == 'manuscript':
        fields.append(('url', ('https://doi.org/' + p['doi']) if p.get('doi') else (url(paper_path(p)) if p['publication_status'] == 'manuscript' else p['original_url'])))
    notes = []
    if p.get('publication_language', p.get('language')) == 'ru':
        notes.append('In Russian; English title supplied for discovery')
    if p['publication_status'] == 'accepted':
        notes.append('Accepted manuscript for ' + p['venue'])
    elif p['publication_status'] == 'manuscript':
        notes.append('Author manuscript associated with ' + p['venue'] + '; final publication details pending')
    if notes:
        fields.append(('note', '; '.join(notes)))
    lines = [f'@{typ}{{{p["id"]},']
    lines += [f'  {key} = {{{bib_escape(value)}}},' for key, value in fields]
    lines.append('}')
    return '\n'.join(lines) + '\n'


def ris(p):
    lines = ['TY  - ' + ('UNPB' if p['publication_status'] != 'published' else ('JOUR' if p['type'] == 'journal' else 'CPAPER'))]
    for author in p['authors']:
        tokens = author.split()
        lines.append('AU  - ' + tokens[-1] + ', ' + ' '.join(tokens[:-1]))
    lines += [f"TI  - {p['title']}", f"PY  - {p['year']}"]
    if p['publication_status'] == 'published':
        lines.append(f"T2  - {p['venue']}")
    else:
        lines.append('N1  - ' + STATUSES[p['publication_status']] + ' associated with ' + p['venue'])
    for field, tag in [('volume', 'VL'), ('issue', 'IS'), ('doi', 'DO')]:
        if p.get(field):
            lines.append(f'{tag}  - {p[field]}')
    if p.get('pages'):
        pages = re.split(r'[\u2013\u2014-]', str(p['pages']))
        lines.append('SP  - ' + pages[0])
        if len(pages) > 1:
            lines.append('EP  - ' + pages[-1])
    if p.get('doi') or p.get('original_url') or p['publication_status'] == 'manuscript':
        lines.append('UR  - ' + ('https://doi.org/' + p['doi'] if p.get('doi') else (url(paper_path(p)) if p['publication_status'] == 'manuscript' else p['original_url'])))
    lines += ['LA  - ' + ('Russian' if p.get('publication_language', p['language']) == 'ru' else 'English'), 'ER  -', '']
    return '\n'.join(lines)


def metadata(p):
    fields = [('citation_title', p['title'])]
    fields += [('citation_author', author) for author in p['authors']]
    # Scholar's date is the year used in the displayed reference, including manuscript citations.
    fields.append(('citation_publication_date', publication_date(p).replace('-', '/')))
    if p['publication_status'] == 'published':
        fields.append(('citation_journal_title' if p['type'] == 'journal' else 'citation_conference_title', p['venue']))
    for field, tag in [('volume', 'citation_volume'), ('issue', 'citation_issue'), ('doi', 'citation_doi')]:
        if p.get(field):
            fields.append((tag, p[field]))
    if p.get('pages'):
        pages = re.split(r'[\u2013\u2014-]', str(p['pages']))
        fields.append(('citation_firstpage', pages[0]))
        if len(pages) > 1:
            fields.append(('citation_lastpage', pages[-1]))
    fields.append(('citation_abstract_html_url', url(paper_path(p))))
    if p.get('issn'):
        fields.append(('citation_issn', p['issn']))
    if p.get('files'):
        fields.append(('citation_pdf_url', url(paper_path(p) + 'paper.pdf')))
    return '\n'.join(f'<meta name="{tag}" content="{e(value)}">' for tag, value in fields)


def schema_article(p):
    data = {'@context': 'https://schema.org', '@type': 'ScholarlyArticle',
            '@id': url(paper_path(p)) + '#article', 'url': url(paper_path(p)),
            'headline': p['title'], 'name': p['title'], 'description': p['summary'],
            'author': [{'@type': 'Person', 'name': a} for a in p['authors']],
            'inLanguage': p.get('publication_language', p['language']), 'creativeWorkStatus': STATUSES[p['publication_status']]}
    if p['publication_status'] == 'published':
        data['isPartOf'] = {'@type': 'CreativeWork', 'name': p['venue']}
    if p.get('abstract_kind') != 'author_overview_no_source_abstract':
        data['abstract'] = p['abstract']
    if p['publication_status'] == 'published':
        data['datePublished'] = publication_date(p)
    if p.get('doi'):
        data['identifier'] = {'@type': 'PropertyValue', 'propertyID': 'DOI', 'value': p['doi']}
        data['sameAs'] = 'https://doi.org/' + p['doi']
    if p.get('files'):
        data['encoding'] = {'@type': 'MediaObject', 'encodingFormat': 'application/pdf',
                            'contentUrl': url(paper_path(p) + 'paper.pdf'), 'inLanguage': p['files'][0]['language']}
    return data


def shell(title, description, body, path='', active='', p=None):
    doc_title = CONFIG['name'] + ' | ' + CONFIG['title'] if path == '' else title + ' | ' + CONFIG['name']
    nav = ''.join(f'<a href="{local(dest)}"{f" aria-current={chr(34)}page{chr(34)}" if active == name else ""}>{name}</a>'
                  for name, dest in [('Home', ''), ('Research', 'research/'), ('Publications', 'publications/'), ('About', 'about/')])
    structured = schema_article(p) if p else {
        '@context': 'https://schema.org', '@type': 'ProfilePage' if active == 'About' else 'WebPage',
        'name': title, 'url': url(path), 'description': description,
        'about': {'@type': 'Person', 'name': CONFIG['name'], 'url': url('about/'),
                  'sameAs': [x['url'] for x in CONFIG['profiles']]}}
    jsonld = json.dumps(structured, ensure_ascii=False).replace('<', '\\u003c')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(doc_title)}</title><meta name="description" content="{e(description)}">
<meta name="robots" content="{'index,follow' if PRODUCTION else 'noindex,nofollow'}">
<link rel="canonical" href="{e(url(path))}">
<meta property="og:type" content="{'article' if p else 'website'}"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}"><meta property="og:url" content="{e(url(path))}">
<meta property="og:site_name" content="{e(CONFIG['name'])}"><meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary"><meta name="theme-color" content="#116b69">
{metadata(p) if p else ''}
<link rel="icon" type="image/svg+xml" href="{local('assets/favicon.svg')}">
<link rel="stylesheet" href="{local('assets/styles.css')}"><script src="{local('assets/site.js')}" defer></script>
{analytics_script()}
<script type="application/ld+json">{jsonld}</script></head><body>
<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header"><div class="container header-inner"><a class="brand" href="{local()}"><img class="author-photo" src="{local('assets/ruslan-zakirzyanov.jpg')}" alt="" width="48" height="48" decoding="async"><span>{e(CONFIG['name'])}<small>Industrial automation research</small></span></a><nav class="nav" aria-label="Main navigation">{nav}</nav></div></header>
<main id="main">{body}</main>
<footer class="site-footer"><div class="container"><div class="footer-top"><div><div class="footer-name">{e(CONFIG['name'])}</div><p>Automated engineering of industrial process control systems.</p></div><div class="footer-links"><a href="{local('research/')}">Research</a><a href="{local('publications/')}">Publications</a><a href="{local('about/')}">About &amp; profiles</a></div></div><div class="footer-bottom"><span>Research articles retain their respective copyrights and licenses.</span><a href="{local('rights/')}">Versions &amp; reuse</a>{'<button class="text-button analytics-preferences" type="button" data-analytics-preferences hidden>Analytics preferences</button>' if analytics_id() else ''}</div></div></footer>
{analytics_controls()}
</body></html>'''


def write(path, text):
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='utf-8', newline='\n')


def original_link(p):
    if p.get('doi'):
        return 'https://doi.org/' + p['doi']
    return p.get('original_url')


def paper_row(p, with_search=False):
    attrs = ''
    if with_search:
        searchable = ' '.join([p['title'], p['summary'], p['venue'], ' '.join(p['authors']), ' '.join(p['topics']), str(p['year']), p.get('doi') or '']).lower()
        attrs = f' data-paper data-year="{p["year"]}" data-type="{p["type"]}" data-topics="{e(" ".join(p["topics"]))}" data-search="{e(searchable)}"'
    language = 'English full text' if p['language'] == 'en' else 'Russian full text'
    links = f'<a href="{local(paper_path(p))}">Read about this work</a>'
    if p.get('files'):
        links += f'<a href="{local(paper_path(p) + "paper.pdf")}">PDF</a>'
    links += f'<a href="{local(paper_path(p))}#cite">Cite</a>'
    if p.get('doi'):
        links += external('https://doi.org/' + p['doi'], 'DOI')
    status = status_badge(p)
    return f'''<article class="publication-row"{attrs}><div class="publication-year">{p['year']}</div><div><div class="meta-line"><span class="tag">{label_type(p)}</span>{status}<span>{language}</span></div><h3><a href="{local(paper_path(p))}">{e(p['title'])}</a></h3><p class="venue">{e(p['venue'])}</p><p>{e(p['summary'])}</p><div class="row-links">{links}</div></div></article>'''


def engineering_workflow(wide=False):
    # Keep labels in normal HTML flow so their boxes grow with wrapping and zoom.
    layout = ' lifecycle-wide' if wide else ''
    return f'''<figure class="architecture lifecycle{layout}">
<p class="diagram-heading">From RFQ to engineering documentation</p>
<ol class="lifecycle-flow" aria-label="Target engineering workflow">
<li class="lifecycle-node"><strong>RFQ</strong><p>Unstructured request for quotation</p></li>
<li class="lifecycle-transition"><span class="lifecycle-method"><strong>LLM</strong><span>Requirements formalization</span></span><span class="lifecycle-arrow" aria-hidden="true"></span></li>
<li class="lifecycle-node lifecycle-model"><strong>Formal model</strong><p>Requirements, constraints and system relationships</p></li>
<li class="lifecycle-transition"><span class="lifecycle-method"><strong>ML/DL optimization + LLM</strong><span>Design and document generation</span></span><span class="lifecycle-arrow" aria-hidden="true"></span></li>
<li class="lifecycle-node lifecycle-documentation"><strong>Engineering documentation</strong><ul class="lifecycle-outputs"><li>CAD drawings</li><li>BOM <span>(Bill of Materials)</span></li><li>Text documents</li></ul></li>
</ol>
<figcaption>Target workflow for the research programme. Current publications address individual stages.</figcaption>
</figure>'''


def home():
    priorities = [5, 28, 3, 23]
    selected = []
    for source_id in priorities:
        match = next((p for p in PAPERS if source_id in p.get('source_ids', [])), None)
        if match and match not in selected:
            selected.append(match)
    selected = selected or PAPERS[:4]
    topic_links = ''.join(f'<a href="{local("research/")}#{key}">{e(value[0])}</a>' for key, value in TOPICS.items())
    topic_cards = ''
    descriptions = {
        'requirements': 'How can unstructured technical documents be turned into explicit, traceable constraints for industrial control system design?',
        'optimization': 'How can controllers, I/O modules and communication devices be selected and organized while balancing cost, reliability and engineering constraints?',
        'verification': 'How do sampling, communication delays and hardware choices affect the behavior of the controlled process?',
    }
    for key, (title, _) in TOPICS.items():
        topic_cards += f'<article class="topic-card"><h3>{title}</h3><p>{descriptions[key]}</p><a href="{local("research/")}#{key}">Explore this research area</a></article>'
    body = f'''<div class="container"><section class="hero"><div><span class="eyebrow">AI, optimization &amp; industrial automation</span><h1>Automated engineering of industrial control systems.</h1><p class="lead">{e(CONFIG['description'])}</p><div class="actions"><a class="button" href="{local('publications/')}">Explore publications</a><a class="button secondary" href="{local('research/')}">Research overview</a></div><p class="author-line">Ruslan Zakirzyanov · NEXT Engineering LLC · Kazan, Russia</p></div>{engineering_workflow()}</section></div>
<div class="research-strip"><div class="container"><p>Connected research areas</p><div class="topic-links">{topic_links}</div></div></div>
<section class="section"><div class="container"><div class="section-header"><div><span class="eyebrow">Selected publications</span><h2>Methods, models and evidence.</h2></div><p class="section-note">Studies in hardware architecture synthesis, metaheuristic optimization and model-based verification.</p></div><div class="publication-list">{''.join(paper_row(p) for p in selected)}</div><div class="actions"><a class="button secondary" href="{local('publications/')}">Browse all {len(PAPERS)} publications</a><a class="section-link" href="{local('publications/all-publications.bib')}">Download bibliography</a></div></div></section>
<section class="section soft"><div class="container"><div class="section-header"><div><span class="eyebrow">Research perspective</span><h2>Connecting the stages of design.</h2></div></div><div class="topic-grid">{topic_cards}</div></div></section>'''
    write('index.html', shell(CONFIG['title'], CONFIG['description'], body, active='Home'))


def catalogue():
    years = sorted({p['year'] for p in PAPERS}, reverse=True)
    options = lambda pairs: ''.join(f'<option value="{e(k)}">{e(v)}</option>' for k, v in pairs)
    body = f'''<header class="page-head"><div class="container"><span class="eyebrow">Research archive</span><h1>Publications</h1><p class="lead">Journal articles, conference papers and author manuscripts. Each record brings together the research context, available full texts and citation details.</p><div class="row-links"><a href="{local('publications/all-publications.bib')}">Complete bibliography · BibTeX</a><a href="{local('publications/all-publications.ris')}">Complete bibliography · RIS</a></div></div></header>
<div class="container"><form class="filters js-only" role="search" onsubmit="return false"><div class="filter"><label for="paper-search">Search publications</label><input id="paper-search" type="search" placeholder="Title, topic, venue or DOI" autocomplete="off"></div><div class="filter"><label for="filter-year">Year</label><select id="filter-year"><option value="">All years</option>{options((y,y) for y in years)}</select></div><div class="filter"><label for="filter-type">Publication type</label><select id="filter-type"><option value="">All types</option>{options(TYPES.items())}</select></div><div class="filter"><label for="filter-topic">Research area</label><select id="filter-topic"><option value="">All areas</option>{options((k,v[0]) for k,v in TOPICS.items())}</select></div></form><div class="filter-footer js-only"><span id="result-count" role="status" aria-live="polite">{len(PAPERS)} publications</span><button class="text-button" id="reset-filters" type="button">Reset filters</button></div><noscript><p>All publications are listed below. Search and filters are available with JavaScript enabled.</p></noscript><div class="publication-list" data-catalogue>{''.join(paper_row(p, True) for p in PAPERS)}</div><p class="empty-results" id="empty-results" hidden>No publications match these filters. Try a broader search.</p><div class="section"><p class="caption">English descriptions accompany all records. The language and version of each full text are identified separately. Original publications retain their own bibliographic identity.</p></div></div>'''
    write('publications/index.html', shell('Publications', 'Publications by Ruslan Zakirzyanov on industrial control architecture, optimization, requirements formalization and verification.', body, 'publications/', 'Publications'))
    write('publications/all-publications.bib', '\n'.join(bibtex(p) for p in PAPERS))
    write('publications/all-publications.ris', '\n'.join(ris(p) for p in PAPERS))


def related_list(papers):
    return '<ul class="related-list">' + ''.join(f'<li><a href="{local(paper_path(p))}">{e(p["title"])}</a><small>{p["year"]} · {e(label_type(p))}</small></li>' for p in papers) + '</ul>'


def research():
    intros = {
        'requirements': 'A design starts with documents that describe signals, equipment, operating conditions and performance expectations. Research in this area examines how language models can extract requirements and express them in a structured form suitable for subsequent engineering decisions. Traceability to the source document is essential.',
        'optimization': 'A distributed process control system combines catalog devices with fixed capabilities. The research formulates architecture synthesis as constrained selection and connection of these devices. Studies investigate ant colony optimization, alternative metaheuristics and learned selection policies, with attention to feasibility, cost and variability across runs.',
        'verification': 'A feasible hardware configuration must also support the required control behavior. These studies connect hardware architecture to communication delays, sampling and process dynamics. Dynamic models provide a way to compare architectures and assess closed-loop behavior under the assumptions of a specific case study.',
    }
    sections = ''
    for key, (title, _) in TOPICS.items():
        matching = [p for p in PAPERS if key in p['topics']]
        # A representative selection, with a filtered route to the complete set.
        preferred = sorted(matching, key=lambda p: (p['type'] == 'journal', p['year']), reverse=True)[:4]
        related = related_list(preferred) if preferred else '<p>Related work is being documented in the publication archive.</p>'
        sections += f'<section class="research-topic" id="{key}"><div><h2>{title}</h2><p>{intros[key]}</p><a href="{local("publications/")}?topic={key}">All publications in this area</a></div><div>{related}</div></section>'
    body = f'''<header class="page-head"><div class="container"><span class="eyebrow">Research</span><h1>From requirements to a verified design.</h1><p class="lead">The scientific objective is to connect the stages of industrial process control system design through explicit requirements, computational methods and engineering verification.</p><div class="row-links"><a href="{local('research/researchers/')}">Selected researchers and reading links</a></div></div></header><div class="container"><div class="research-intro"><div><h2>A connected engineering problem.</h2><p>Industrial process control systems bring together hardware, communication networks and the dynamics of a physical process. Decisions made at one stage constrain the next: requirements shape the architecture, and the architecture affects the performance that can be achieved.</p><p>The target workflow begins with an unstructured request for quotation (RFQ). Large language models (LLMs) support its translation into a formal system model. Machine learning and deep learning (ML/DL), optimization methods and LLMs then support design decisions and the generation of CAD drawings, a bill of materials (BOM) and text documents. The publications investigate individual parts of this broader research objective.</p></div><div class="principles"><h3>Explicit constraints</h3><p>Represent engineering requirements in a form that can be checked during design.</p><h3>Evidence-based comparison</h3><p>Compare feasible solutions, computational effort and result variability within a defined experimental setting.</p><h3>Connection to process dynamics</h3><p>Evaluate hardware choices in relation to the behavior of the controlled process.</p></div></div>{engineering_workflow(wide=True)}{sections}</div>'''
    write('research/index.html', shell('Research', 'Research on linking requirements formalization, industrial control architecture synthesis and dynamic verification.', body, 'research/', 'Research'))


def researchers():
    catalogue = json.loads((ROOT / 'data/researchers.json').read_text(encoding='utf-8'))
    sections = []
    for group in catalogue['groups']:
        entries = []
        for person in group['researchers']:
            resources = ''.join(external(item['url'], e(item['label'])) for item in person['resources'])
            resources = f'<div class="row-links">{resources}</div>' if resources else ''
            entries.append(f'<li><h3>{external(person["url"], e(person["name"]))}</h3><p>{e(person["description"])}</p>{resources}</li>')
        sections.append(f'<section class="researcher-group" id="{e(group["id"])}"><div><h2>{e(group["title"])}</h2><p>{e(group["description"])}</p></div><ul class="researcher-list">{"".join(entries)}</ul></section>')
    jump_links = ''.join(f'<a href="#{e(group["id"])}">{e(group["title"])}</a>' for group in catalogue['groups'])
    body = f'''<header class="page-head"><div class="container"><div class="breadcrumb"><a href="{local('research/')}">Research</a> / Selected researchers</div><h1>Selected researchers</h1><p class="lead">A curated reading guide to researchers whose work is relevant to the path from an unstructured RFQ to formal system models, optimized architectures and engineering documentation.</p><div class="row-links">{jump_links}</div></div></header><div class="container researcher-directory"><p class="researcher-intro">The descriptions explain the connection to this research programme. Names link to institutional pages, author-maintained profiles or ORCID records; additional links provide starting points for reading.</p>{''.join(sections)}<p class="caption">Links and research descriptions reviewed on {e(catalogue['reviewed_on'])}.</p></div>'''
    write('research/researchers/index.html', shell('Selected researchers', 'Researchers in requirements engineering, formal system models, design automation, metaheuristics and industrial control relevant to this research programme.', body, 'research/researchers/', 'Research'))


def paper_page(p):
    path = paper_path(p)
    files = p.get('files', [])
    downloads = ''
    for i, f in enumerate(files):
        filename = 'paper.pdf' if i == 0 else f.get('download_name', f'version-{i+1}.pdf')
        source = (ROOT / f['file']).resolve()
        if not source.is_relative_to(ROOT.resolve()) or not source.is_file():
            raise ValueError(f'Missing or out-of-project PDF: {source}')
        if source.stat().st_size > 5_000_000:
            raise ValueError(f'PDF exceeds Scholar 5 MB recommendation: {source}')
        target = OUT / path / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        downloads += f'<a class="button{ " secondary" if i else ""}" href="{local(path+filename)}">Download {"English" if f["language"] == "en" else "Russian"} PDF</a><p class="availability-note">{e(f["label"])}'
        if f.get('license_url'):
            downloads += ' · ' + external(f['license_url'], e(f['license']))
        elif f.get('license'):
            downloads += ' · ' + e(f['license'])
        downloads += '</p>'
    if not files:
        downloads = '<p class="availability-note">Follow the publication links for the source record and available full text.</p>' if (original_link(p) or p.get('external_fulltext_url')) else '<p class="availability-note">Bibliographic record and English research overview.</p>'
    source_url = original_link(p)
    source_label = p.get('source_link_label') or ('View original publication' if p['publication_status'] == 'published' else 'View manuscript record')
    source_button = external(source_url, e(source_label), 'button secondary')
    fulltext_button = external(p.get('external_fulltext_url'), 'Read author manuscript', 'button secondary') if p.get('external_fulltext_url') != source_url else ''
    cite = citation(p)
    bib = bibtex(p)
    related = [q for q in PAPERS if q['id'] != p['id'] and set(q['topics']) & set(p['topics'])]
    related.sort(key=lambda q: (len(set(q['topics']) & set(p['topics'])), q['type'] == 'journal', q['year']), reverse=True)
    details = [('Manuscript year' if p['publication_status'] == 'manuscript' else 'Year', p['year']), ('Type', label_type(p)), ('Status', STATUSES[p['publication_status']]), ('Full-text language', 'English' if p['language'] == 'en' else 'Russian')]
    if p.get('pages'):
        details.append(('Pages', p['pages']))
    if p.get('doi'):
        details.append(('DOI', external('https://doi.org/'+p['doi'], e(p['doi']))))
    detail_html = ''.join(f'<dt>{key}</dt><dd>{value if key == "DOI" else e(value)}</dd>' for key, value in details)
    english_note = ''
    if p['language'] == 'ru':
        english_note = '<p class="language-note">English research overview. The source text is in Russian.' + (' The title and abstract are translated for this page.' if p.get('title_kind') == 'translated' else '') + '</p>'
    notes = f'<p class="language-note">{e(p["citation_note"])}</p>' if p.get('citation_note') else ''
    counterparts = ''
    for version in p.get('related_publications', []):
        link = 'https://doi.org/' + version['doi'] if version.get('doi') else version.get('url')
        counterparts += '<p class="language-note">' + external(link, e(version['title'])) + '. ' + e(version.get('note', 'Related publication with a separate bibliographic record.')) + '</p>'
    abstract_heading = 'Abstract'
    abstract_explanation = ''
    if p.get('abstract_kind') == 'translated_from_russian':
        abstract_explanation = '<p class="language-note">English translation of the complete original abstract.</p>'
    elif p.get('abstract_kind') == 'author_overview_no_source_abstract':
        abstract_heading = 'From the paper'
        abstract_explanation = '<p class="language-note">English translation of the opening passage. The source contribution has no separate abstract.</p>'
    web_notice = '<p class="rights-notice">' + e(p['web_notice']) + '</p>' if p.get('web_notice') else ''
    body = f'''<header class="paper-head"><div class="container"><div class="breadcrumb"><a href="{local('publications/')}">Publications</a> / {p['year']}</div><div class="meta-line"><span class="tag">{label_type(p)}</span>{status_badge(p)}<span>{p['year']}</span></div><h1>{e(p['title'])}</h1><p class="authors">{e(', '.join(p['authors']))}</p><p class="paper-venue">{e(p['venue'])}</p></div></header>
<div class="container paper-layout"><div class="paper-main"><section id="overview"><div class="section-label">Research overview</div><h2>The problem and the approach</h2><p>{e(p['summary'])}</p>{english_note}</section><section id="abstract"><h2>Abstract</h2><div class="abstract"><p>{e(p['abstract'])}</p></div></section><section id="contribution"><h2>What this work contributes</h2><ul>{''.join('<li>'+e(x)+'</li>' for x in p['contributions'])}</ul></section><section id="scope"><h2>Scope and limitations</h2><ul>{''.join('<li>'+e(x)+'</li>' for x in p['limitations'])}</ul></section><section id="cite"><h2>Cite this work</h2>{notes}{counterparts}<div class="citation-box"><p id="citation-text">{e(cite)}</p><div class="citation-controls"><button class="button secondary js-only" type="button" data-copy="citation-text" data-feedback="copy-feedback">Copy citation</button><a class="button secondary" href="{local(path+'citation.bib')}" download>Download BibTeX</a><a class="button secondary" href="{local(path+'citation.ris')}" download>Download RIS</a></div><span id="copy-feedback" class="copy-feedback" role="status" aria-live="polite"></span><details class="citation-code"><summary>View BibTeX</summary><pre>{e(bib)}</pre></details></div></section><section id="related"><h2>Related research</h2>{related_list(related[:3])}</section></div><aside class="paper-aside" aria-label="Publication details"><div class="sticky"><div class="aside-box"><h2>Read &amp; reference</h2>{downloads}{source_button}{fulltext_button}<dl class="detail-list">{detail_html}</dl></div><nav class="toc" aria-label="On this page"><strong>On this page</strong><ul><li><a href="#overview">Research overview</a></li><li><a href="#abstract">Abstract</a></li><li><a href="#contribution">Contribution</a></li><li><a href="#scope">Scope and limitations</a></li><li><a href="#cite">Citation</a></li><li><a href="#related">Related research</a></li></ul></nav></div></aside></div>'''
    body = body.replace('<h2>Abstract</h2><div class="abstract">', '<h2>'+abstract_heading+'</h2>'+abstract_explanation+'<div class="abstract">')
    body = body.replace('<a href="#abstract">Abstract</a>', '<a href="#abstract">'+abstract_heading+'</a>')
    if web_notice:
        body = body.replace('</p></div></header>', '</p>'+web_notice+'</div></header>', 1)
    write(path + 'index.html', shell(p['title'], p['summary'], body, path, 'Publications', p))
    write(path + 'citation.bib', bib)
    write(path + 'citation.ris', ris(p))


def about():
    profiles = ''.join(f'<li>{external(x["url"], e(x["name"]))}<small>{e(x["description"])}</small></li>' for x in CONFIG['profiles'])
    body = f'''<header class="page-head"><div class="container"><span class="eyebrow">About</span><h1>Ruslan Zakirzyanov</h1><p class="lead">Industrial automation research at the intersection of engineering requirements, artificial intelligence, optimization and control.</p></div></header><div class="container about-layout"><div><h2>Research perspective</h2><p>My research addresses the automated design of industrial process control systems. I study how requirements can be formalized, how hardware architectures can be synthesized from available components, and how the resulting design can be verified against structural and dynamic constraints.</p><p>The broader scientific objective is to connect these stages: from an unstructured RFQ to a verified architecture, bill of materials and engineering documentation. The publications collected here report individual methods, comparisons and industrial case studies within this direction.</p><p>All publication descriptions on this website are in English. Full texts retain their original language or are explicitly identified as author translations. Citation records refer to the corresponding original publication.</p><div class="actions"><a class="button" href="{local('publications/')}">Explore publications</a><a class="button secondary" href="{local('research/')}">Research overview</a></div></div><aside><h2>Profiles &amp; identifiers</h2><ul class="profile-list">{profiles}</ul><div class="about-meta"><h3>Affiliation &amp; contact</h3><p>{e(CONFIG['affiliation'])}<br>{e(CONFIG['location'])}</p>{external('mailto:'+CONFIG['email'], e(CONFIG['email']))}</div></aside></div>'''
    write('about/index.html', shell('About Ruslan Zakirzyanov', 'Research interests, affiliation, contact information and verified scholarly profiles of Ruslan Zakirzyanov.', body, 'about/', 'About'))


def rights():
    body = '''<header class="page-head"><div class="container"><span class="eyebrow">Publication archive</span><h1>Versions &amp; reuse</h1><p class="lead">Each publication has its own bibliographic identity, document version and reuse conditions.</p></div></header><div class="container"><div class="legal-content"><h2>Which version am I reading?</h2><p>A published version is the publisher's version of record. An accepted manuscript is the author's text incorporating peer-review changes before publisher processing. An author's English translation is a translation of the identified original; it is not automatically an accepted manuscript or a separate publication.</p><p>The version and language are stated beside each hosted download. If a hosted copy is unavailable, the publication page links to an original record or an existing author manuscript where available.</p><h2>Citing a publication</h2><p>Use the citation supplied on the publication page and check that it corresponds to the result you are referencing. Russian and English proceedings can have different titles, page numbers and identifiers. Related editions are identified separately where this distinction applies.</p><h2>Copyright and licenses</h2><p>Research articles retain the copyright and license of their respective authors or publishers. A license applying to one article does not apply to the entire archive. Creative Commons downloads include the applicable license link and attribution. IEEE author manuscripts retain the IEEE copyright notice and a link to the original publication.</p><p>Any permission to read a document should not be interpreted as permission for unrestricted redistribution, adaptation or commercial reuse. Consult the license or publisher policy linked from the individual record.</p><h2>Website privacy</h2><p>This website uses no analytics scripts, advertising trackers or tracking cookies. Publication search and filters run in your browser. External scholarly profiles and publishers apply their own privacy policies; hosting is provided by GitHub Pages.</p></div></div>'''
    privacy_heading = '<h2>Website privacy</h2>'
    body = body.replace(privacy_heading, '<h2 id="website-privacy">Website privacy</h2>')
    if analytics_id():
        body = body.replace('This website uses no analytics scripts, advertising trackers or tracking cookies.',
                            'With your permission, this website uses Google Analytics 4 to measure page views, visits, traffic sources and interactions such as clicks on PDF downloads. Google receives usage and device information and may store analytics cookies in your browser. The Google tag loads only after you allow analytics. Advertising storage, advertising user data, advertising personalization and Google signals are disabled by this website. Your consent choice is stored locally in your browser. You can decline analytics or withdraw consent using Analytics preferences in the footer; this stops further collection and removes this site\'s Google Analytics cookies. Withdrawal does not delete data already sent to Google. See <a href="https://policies.google.com/privacy">Google\'s privacy policy</a>.')
    write('rights/index.html', shell('Versions and reuse', 'Document versions, citations, article licenses and privacy information for the publication archive.', body, 'rights/'))


def main():
    global BASE, PRODUCTION, PAPERS, ALL_PAPERS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--production', action='store_true', help='Enable indexing for the configured public URL.')
    parser.add_argument('--base-url', help='Override the canonical URL; normally set in data/site.json.')
    args = parser.parse_args()
    PRODUCTION = args.production
    analytics_id()  # Reject invalid configuration before replacing the output directory.
    if args.base_url:
        BASE = args.base_url.rstrip('/')
    if urlsplit(BASE).scheme not in ('http', 'https') or not urlsplit(BASE).netloc:
        raise ValueError('A complete HTTP(S) base URL is required.')
    ALL_PAPERS = json.loads((ROOT / 'data/publications.json').read_text(encoding='utf-8'))
    PAPERS = [p for p in ALL_PAPERS if p.get('release') and p['publication_status'] in STATUSES]
    PAPERS.sort(key=lambda p: (publication_date(p), p['type'] == 'journal', p['title']), reverse=True)
    ids = [p['id'] for p in PAPERS]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate publication IDs.')
    for p in PAPERS:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', p['id']):
            raise ValueError(f'Unsafe publication ID: {p["id"]}')
        for field in ('title', 'abstract', 'summary', 'venue'):
            if not p.get(field):
                raise ValueError(f'Missing {field} in {p["id"]}')
        if not p.get('contributions') or not p.get('limitations'):
            raise ValueError('Every publication needs evidence and scope information.')
    # The output path is fixed inside this project; never delete a caller-supplied path.
    if OUT.resolve().parent != ROOT.resolve() or OUT.name != 'dist':
        raise ValueError('Output path escaped the project.')
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / 'assets', OUT / 'assets')
    home(); catalogue(); research(); researchers(); about(); rights()
    for paper in PAPERS:
        paper_page(paper)
    missing = '<div class="container"><div class="not-found"><span class="eyebrow">Page not found</span><h1>This page is not in the archive.</h1><p>Browse the publication catalogue or return to the research overview.</p><div class="actions"><a class="button" href="'+local('publications/')+'">Publications</a><a class="button secondary" href="'+local()+'">Home</a></div></div></div>'
    write('404.html', shell('Page not found', 'The requested page was not found.', missing, '404.html'))
    write('.nojekyll', '')
    pages = ['', 'research/', 'research/researchers/', 'publications/', 'about/', 'rights/'] + [paper_path(p) for p in PAPERS]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join('<url><loc>'+xml_escape(url(p))+'</loc></url>' for p in pages) + '\n</urlset>\n'
    write('sitemap.xml', sitemap)
    write('robots.txt', ('User-agent: *\nAllow: /\nSitemap: '+url('sitemap.xml')+'\n') if PRODUCTION else 'User-agent: *\nDisallow: /\n')
    held_path = ROOT / 'review/withheld-publications.json'
    held_count = len(json.loads(held_path.read_text(encoding='utf-8'))) if held_path.exists() else len(ALL_PAPERS) - len(PAPERS)
    report = {'mode': 'production' if PRODUCTION else 'preview', 'base_url': BASE, 'publications': len(PAPERS),
              'pages': len(pages), 'hosted_pdfs': sum(len(p.get('files', [])) for p in PAPERS),
              'withheld_records': held_count, 'google_analytics_enabled': bool(analytics_id())}
    (ROOT / 'review').mkdir(exist_ok=True)
    (ROOT / 'review/build-report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
