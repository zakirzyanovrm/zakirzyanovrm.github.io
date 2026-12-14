"""Validate built pages, scholarly metadata, citation exports and local links."""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'dist'
CONFIG = json.loads((ROOT / 'data/site.json').read_text(encoding='utf-8'))
REPORT = json.loads((ROOT / 'review/build-report.json').read_text(encoding='utf-8'))
BASE = REPORT['base_url'].rstrip('/')
BASE_PATH = urlsplit(BASE).path.rstrip('/')
ERRORS = []


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.meta = {}
        self.ids = set()
        self.links = []
        self.h1 = 0
        self.language = None
        self.canonical = None
        self.title = ''
        self.title_active = False
        self.script = False
        self.script_type = ''
        self.script_text = ''
        self.scripts = []
        self.structured = []
        self.visible = []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html':
            self.language = a.get('lang')
        if tag == 'h1':
            self.h1 += 1
        if tag == 'title':
            self.title_active = True
        if tag == 'meta':
            self.meta.setdefault(a.get('name', a.get('property', '')), []).append(a.get('content', ''))
        if a.get('id'):
            if a['id'] in self.ids:
                ERRORS.append(f'{self.path}: duplicate id {a["id"]}')
            self.ids.add(a['id'])
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a.get('href')
        for attribute in ('href', 'src'):
            if a.get(attribute):
                self.links.append(a[attribute])
        if tag == 'script':
            self.scripts.append(a)
            self.script = True
            self.script_type = a.get('type', '')
            self.script_text = ''

    def handle_endtag(self, tag):
        if tag == 'title':
            self.title_active = False
        if tag == 'script':
            if self.script_type == 'application/ld+json':
                try:
                    self.structured.append(json.loads(self.script_text))
                except ValueError:
                    ERRORS.append(f'{self.path}: invalid JSON-LD')
            self.script = False

    def handle_data(self, data):
        if self.title_active:
            self.title += data
        if self.script:
            self.script_text += data
        else:
            self.visible.append(data)


def fail(condition, message):
    if not condition:
        ERRORS.append(message)


def resolve_link(page, target):
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc:
        if parsed.scheme in ('mailto', 'data', 'tel'):
            return None, ''
        if parsed.netloc != urlsplit(BASE).netloc:
            fail(parsed.scheme in ('http', 'https'), f'{page.path}: unsupported link {target}')
            return None, ''
    raw = unquote(parsed.path)
    if raw.startswith('/'):
        if BASE_PATH:
            fail(raw == BASE_PATH or raw.startswith(BASE_PATH+'/'), f'{page.path}: link misses project base path {target}')
            raw = raw[len(BASE_PATH):]
        path = OUT / raw.lstrip('/')
    else:
        path = page.path.parent / raw if raw else page.path
    if raw.endswith('/') or path.is_dir():
        path = path / 'index.html'
    path = path.resolve()
    fail(path.is_relative_to(OUT.resolve()), f'{page.path}: link escapes site {target}')
    return path, unquote(parsed.fragment)


def main():
    papers = json.loads((ROOT / 'data/publications.json').read_text(encoding='utf-8'))
    released = [p for p in papers if p.get('release') and p['publication_status'] in ('published', 'accepted', 'manuscript')]
    pages = {p.resolve(): Page(p) for p in OUT.rglob('*.html')}
    fail(bool(released), 'No released publications.')
    fail(len(pages) == len(released)+7, 'Unexpected number of HTML pages.')
    titles = []
    measurement_id = CONFIG.get('analytics', {}).get('google_measurement_id', '')
    analytics_enabled = REPORT['mode'] == 'production' and bool(measurement_id)
    for path, page in pages.items():
        fail(page.language == 'en', f'{path}: wrong document language')
        fail(page.h1 == 1, f'{path}: expected one h1, got {page.h1}')
        fail(bool(page.title.strip()), f'{path}: missing title')
        titles.append(page.title)
        fail(bool(page.meta.get('description', [''])[0]), f'{path}: missing description')
        fail(page.canonical and page.canonical.startswith(BASE+'/'), f'{path}: wrong canonical URL')
        expected_robots = 'index,follow' if REPORT['mode'] == 'production' else 'noindex,nofollow'
        fail(page.meta.get('robots') == [expected_robots], f'{path}: indexing mode is wrong')
        fail(bool(page.structured), f'{path}: missing JSON-LD')
        analytics_scripts = [s for s in page.scripts if s.get('src', '').endswith('/assets/analytics.js')]
        fail(len(analytics_scripts) == int(analytics_enabled), f'{path}: incorrect analytics mode')
        fail(not any('googletagmanager.com' in s.get('src', '') for s in page.scripts), f'{path}: Google tag bypasses visitor consent')
        fail(('analytics-consent' in page.ids) == analytics_enabled, f'{path}: incorrect analytics consent controls')
        if analytics_scripts:
            fail(analytics_scripts[0].get('data-measurement-id') == measurement_id, f'{path}: wrong GA4 measurement ID')
            configured_url = urlsplit(CONFIG['site_url'])
            fail(analytics_scripts[0].get('data-site-origin') == configured_url.scheme + '://' + configured_url.netloc,
                 f'{path}: incorrect production analytics origin')
        visible = ' '.join(page.visible)
        fail(not re.search(r'[\u0400-\u04ff]', visible), f'{path}: non-English Cyrillic text in public page')
        fail(not re.search(r'\b(?:TODO|FIXME|lorem ipsum)\b|XXX-X-XXXX', visible, re.I), f'{path}: unfinished placeholder')
        for target in page.links:
            destination, fragment = resolve_link(page, target)
            if destination:
                fail(destination.is_file(), f'{path}: broken local link {target}')
                if fragment and destination in pages:
                    fail(fragment in pages[destination].ids, f'{path}: missing fragment {target}')
    fail(len(titles) == len(set(titles)), 'Duplicate document titles.')
    seen_dois = set()
    for p in released:
        directory = OUT / 'papers' / p['id']
        page = pages.get((directory / 'index.html').resolve())
        if not page:
            ERRORS.append(f'Missing paper page {p["id"]}')
            continue
        fail(page.meta.get('citation_title') == [p['title']], f'{p["id"]}: citation title mismatch')
        fail(page.meta.get('citation_author') == p['authors'], f'{p["id"]}: author order/name mismatch')
        fail(page.meta.get('citation_publication_date') == [str(p.get('publication_date') or p['year']).replace('-', '/')], f'{p["id"]}: citation date mismatch')
        if p['publication_status'] == 'manuscript':
            fail('citation_conference_title' not in page.meta, f'{p["id"]}: manuscript presented as a published proceedings paper')
            for item in page.structured:
                if item.get('@type') == 'ScholarlyArticle':
                    fail('datePublished' not in item and 'isPartOf' not in item, f'{p["id"]}: manuscript has an unverified publication claim')
        if p.get('doi'):
            doi = p['doi'].lower()
            fail(doi not in seen_dois, f'{p["id"]}: duplicate primary DOI')
            seen_dois.add(doi)
            fail(page.meta.get('citation_doi') == [p['doi']], f'{p["id"]}: DOI mismatch')
        bib = (directory / 'citation.bib').read_text(encoding='utf-8')
        ris = (directory / 'citation.ris').read_text(encoding='utf-8')
        fail(bib.startswith('@') and '\n  author = {' in bib, f'{p["id"]}: invalid BibTeX')
        fail(ris.startswith('TY  - ') and '\nER  -\n' in ris, f'{p["id"]}: invalid RIS')
        fail(ris.count('\nAU  - ') == len(p['authors']), f'{p["id"]}: RIS authors incomplete')
        if p['publication_status'] != 'published':
            fail(bib.startswith('@unpublished{') and ris.startswith('TY  - UNPB'), f'{p["id"]}: manuscript has a published citation type')
        if p.get('files'):
            expected = BASE+'/papers/'+p['id']+'/paper.pdf'
            fail(page.meta.get('citation_pdf_url') == [expected], f'{p["id"]}: PDF URL must share the abstract directory')
            for f in directory.glob('*.pdf'):
                fail(f.read_bytes().startswith(b'%PDF-'), f'{f}: invalid PDF header')
                fail(f.stat().st_size <= 5_000_000, f'{f}: exceeds 5 MB')
        else:
            fail('citation_pdf_url' not in page.meta, f'{p["id"]}: PDF metadata without an actual PDF')
    for p in papers:
        if p not in released:
            fail(not (OUT / 'papers' / p['id']).exists(), f'Unreleased manuscript leaked: {p["id"]}')
    held_path = ROOT / 'review/withheld-publications.json'
    if held_path.exists():
        for p in json.loads(held_path.read_text(encoding='utf-8')):
            fail(not (OUT / 'papers' / p['id']).exists(), f'Private withheld manuscript leaked: {p["id"]}')
    for private_name in ('data', 'review', 'tmp', 'metadata-verification.json', 'pdf-review.json'):
        fail(not (OUT / private_name).exists(), f'Private data in deployment: {private_name}')
    fail(not list(OUT.rglob('*.docx')), 'Editable source document leaked into deployment.')
    sitemap = ET.parse(OUT / 'sitemap.xml')
    sitemap_urls = [x.text for x in sitemap.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
    fail(len(sitemap_urls) == len(released)+6, 'Sitemap incomplete or contains unexpected pages.')
    fail(len(sitemap_urls) == len(set(sitemap_urls)), 'Duplicate sitemap URLs.')
    if ERRORS:
        print('\n'.join(ERRORS))
        raise SystemExit(f'Validation failed: {len(ERRORS)} issue(s).')
    print(f'PASS: {len(pages)} English HTML pages; {len(released)} publication records; metadata, citations, files and local links validated.')


if __name__ == '__main__':
    main()
