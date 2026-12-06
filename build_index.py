#!/usr/bin/env python3
"""Public-only GitHub portfolio discovery and static rendering (standard library)."""
import argparse
import concurrent.futures
import datetime
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
BASE = 'https://agarciam.github.io/'
CATEGORIES = ['Financial Markets & Business Analytics', 'Computational Science & Data Analysis', 'Econophysics & Statistical Research', 'Scientific Software & Optimization', 'Teaching & Educational Resources', 'Source Data & Datasets', 'Other Public Repositories']


def request(url, accept='application/vnd.github+json'):
    req = urllib.request.Request(url, headers={'User-Agent': 'agarciam-public-portfolio', 'Accept': accept})
    with urllib.request.urlopen(req, timeout=25) as response:
        body = response.read()
        return body, response.status, response.url, response.headers.get('Content-Type', '')


def api(path):
    return json.loads(request('https://api.github.com/' + path)[0])


def repositories():
    result = []
    page = 1
    while True:
        batch = api(f'users/agarciam/repos?type=owner&per_page=100&page={page}')
        if not isinstance(batch, list):
            raise ValueError('Repository discovery did not return a list')
        result.extend(r for r in batch if not r.get('private') and r['owner']['login'].lower() == 'agarciam')
        if len(batch) < 100:
            break
        page += 1
    profile = api('users/agarciam')
    if len(result) != profile['public_repos'] or len({r['name'] for r in result}) != len(result):
        raise ValueError('Incomplete or inconsistent public repository discovery; retry later')
    return result


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []
        self.links = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        for k, v in attrs:
            if k in ('href', 'src') and v:
                self.links.append(v)
    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data.strip())


def check_website(url):
    try:
        body, status, final, content_type = request(url, 'text/html')
        if 'html' not in content_type:
            raise ValueError('Response is not HTML')
        parsed = Document()
        parsed.feed(body.decode('utf-8', errors='replace'))
        if 'site not found' in ' '.join(parsed.text).lower()[:500]:
            raise ValueError('Site-not-found response')
        return {'url': url, 'final_url': final, 'status': status, 'verified': True, 'excerpt': ' '.join(parsed.text)[:1600]}
    except Exception as exc:
        return {'url': url, 'verified': False, 'error': str(exc)}


def inspect_repo(repo):
    r = dict(repo)
    r['inspection_errors'] = []
    r['readme'] = ''
    # Raw public files avoid spending one API request per README.
    for filename in ('README.md', 'README.rst', 'README.txt', 'README', 'readme.md'):
        try:
            r['readme'] = request(f"https://raw.githubusercontent.com/agarciam/{r['name']}/{r['default_branch']}/{filename}", 'text/plain')[0].decode('utf-8', errors='replace')
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                r['inspection_errors'].append(f'README {filename}: HTTP {exc.code}')
        except Exception as exc:
            r['inspection_errors'].append(f'README {filename}: {exc}')
    # Root documentation inventory reveals research files even where no README exists.
    try:
        contents = api(f"repos/agarciam/{r['name']}/contents")
        r['root_files'] = [x['name'] for x in contents]
        docs = [x for x in contents if x['type'] == 'file' and ((x['name'].lower().endswith(('.md', '.rst', '.txt', '.cff')) or x['name'] == 'DESCRIPTION') or (not r['readme'] and x['name'] == 'main.py'))][:4]
        r['documentation'] = {x['name']: request(x['download_url'], 'text/plain')[0].decode('utf-8', errors='replace')[:20000] for x in docs if x.get('download_url')}
    except Exception as exc:
        r['inspection_errors'].append(f'Documentation: {exc}')
    return r


def category(repo):
    if repo['name'] in ('agarciam', 'agarciam.github.io'):
        return CATEGORIES[6]
    text = (repo['name'] + ' ' + (repo.get('description') or '') + ' ' + ' '.join(repo.get('topics', []))).lower()
    for words, index in [('portfolio bittrex stock finance financial sentiment reuters ft-api pyft', 0), ('rmt transfer entropy trentool', 2), ('course tutorial notebooks gettingstarted educational', 4), ('toolkit converter optimization', 3), ('clustering tensorflow maps timelapse space', 1)]:
        if any(w in text for w in words.split()):
            return CATEGORIES[index]
    return CATEGORIES[6]


def discover_documents(overrides):
    docs = []
    excluded = overrides.get('exclude_html', [])
    for path in sorted(ROOT.rglob('*.html')):
        rel = path.relative_to(ROOT).as_posix()
        if any(part.startswith('.') or part in ('assets', 'vendor', 'node_modules', '__pycache__') for part in path.relative_to(ROOT).parts) or path.name.lower() == 'index.html' or rel in excluded:
            continue
        parsed = Document()
        parsed.feed(path.read_text(encoding='utf-8'))
        metadata = overrides.get('documents', {}).get(rel, {})
        docs.append(dict(title=path.stem.replace('_', ' ').strip(), description='Standalone educational and research document.', category=CATEGORIES[4], resource_type='Standalone HTML document', related_pages=[], **{'path': rel, 'url': BASE + urllib.parse.quote(rel)}, **{}) | metadata)
        docs[-1]['inspection_excerpt'] = ' '.join(parsed.text)[:2400]
        docs[-1]['missing_dependencies'] = [link for link in parsed.links if not urllib.parse.urlsplit(link).scheme and not link.startswith(('#', '//', 'data:')) and not (ROOT / urllib.parse.unquote(urllib.parse.urlsplit(link).path)).exists()]
    return docs


def make_cards(repos, docs, overrides):
    cards = []
    checks = []
    for r in repos:
        if r['fork'] or r['name'] in overrides.get('exclude_repositories', []):
            continue
        meta = overrides.get('repositories', {}).get(r['name'], {})
        c = dict(title=r['name'].replace('_', ' '), description=r.get('description') or 'Public repository. See source files and documentation for project details.', category=category(r), resource_type='Research project' if not r['fork'] else 'Public repository fork', featured=False, repositories=[r['name']], repository_url=r['html_url'], fork=r['fork'], archived=r['archived'], related_pages=[])
        c.update(meta)
        candidates = []
        if c.get('website'):
            candidates.append(c['website'])
        if r.get('homepage') and r['homepage'].strip().startswith(('https://', 'http://')):
            candidates.append(r['homepage'].strip())
        if r['has_pages']:
            try:
                pages = api(f"repos/agarciam/{r['name']}/pages")
                if pages.get('html_url'):
                    candidates.append(pages['html_url'])
            except Exception as exc:
                r['inspection_errors'].append(f'Pages metadata (may require authentication): {exc}')
        # Probe the standard pattern for every repository, including repositories without has_pages.
        candidates.append(BASE if r['name'] == 'agarciam.github.io' else BASE + urllib.parse.quote(r['name']) + '/')
        c['websites'] = []
        for url in dict.fromkeys(candidates):
            checked = check_website(url)
            checked['repository'] = r['name']
            checked['role'] = 'upstream' if r['fork'] and not url.startswith(BASE) else 'project'
            checks.append(checked)
            c['websites'].append(checked)
        # Infrastructure belongs in the complete catalog, not the project website count.
        available = [x for x in c['websites'] if x['verified'] and x['role'] == 'project' and r['name'] != 'agarciam.github.io']
        c['website'] = available[0]['final_url'] if available else None
        if available and 'resource_type' not in meta:
            c['resource_type'] = 'Published website'
        cards.append(c)
    for doc in docs:
        # related_pages explicitly merges a document into its parent card.
        parent = next((c for c in cards if doc['path'] in c.get('related_pages', [])), None)
        if parent:
            parent.setdefault('documents', []).append(doc)
        else:
            cards.append(doc | {'repositories': [], 'featured': False})
    return cards, checks


def esc(value):
    return html.escape(str(value), quote=True)


def render(cards, overrides):
    identity = overrides['identity']
    links = ' '.join(f'<a href="{esc(url)}">{esc(label)}</a>' for label, url in identity['links'].items() if label in ('Academic website', 'GitHub'))
    schema = json.dumps({'@context': 'https://schema.org', '@type': 'Person', 'name': identity['name'], 'url': BASE, 'sameAs': [url for label, url in identity['links'].items() if label not in ('Email', 'DataBoost Analytics')], 'jobTitle': identity['roles'].split(' · '), 'knowsAbout': identity['research_interests']}, ensure_ascii=False)
    sections = []
    paths = ['M3 17l5-6 4 3 7-10M3 3v18h18', 'M8 3h8v5l5 10a2 2 0 0 1-2 3H5a2 2 0 0 1-2-3L8 8zM6 15h12', 'M4 6h16M4 12h16M4 18h16M8 3v18M16 3v18', 'M9 3h6v5l5 4-5 4v5H9v-5l-5-4 5-4z', 'M2 7l10-4 10 4-10 4zM6 10v7q6 5 12 0v-7M22 7v10', 'M4 5c0-4 16-4 16 0s-16 4-16 0v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0', 'M3 5h7l2 3h9v12H3z']
    visible_categories = [(i, cat) for i, cat in enumerate(CATEGORIES) if any(c['category'] == cat for c in cards)]
    for i, cat in visible_categories:
        group = sorted([c for c in cards if c['category'] == cat], key=lambda c: (not c.get('featured', False), c['title'].lower()))
        entries = []
        for position, c in enumerate(group):
            action = []
            def link(url, label):
                return f'<a href="{esc(url)}">{esc(label)}</a>'
            if c.get('website'):
                action.append(link(c['website'], 'Open course' if c['resource_type'] == 'Educational website' else 'Visit website'))
            if c.get('url'):
                action.append(link(c['url'].removeprefix(BASE), 'Open document'))
            if c.get('resource_type') == 'Source dataset' and c.get('dataset_url'):
                action.append(link(c['dataset_url'], 'View source data'))
            if c.get('repository_url'):
                action.append(link(c['repository_url'], 'Source code' if c.get('website') else 'GitHub repository'))
            for key, label in [('publication_url', 'Related publication'), ('documentation_url', 'Documentation'), ('download_url', 'Download'), ('dataset_url', 'Dataset')]:
                if c.get(key) and not (key == 'dataset_url' and c.get('resource_type') == 'Source dataset'):
                    action.append(link(c[key], label))
            for doc in c.get('documents', []):
                action.append(link(doc['url'], doc['title']))
            status = ' · '.join([c['resource_type']] + (['Fork'] if c.get('fork') else []) + (['Archived'] if c.get('archived') else []))
            card_class = "card span-row" if len(group) % 2 and position == len(group) - 1 else "card"
            entries.append(f'<article class="{card_class}" data-search="{esc(c["title"] + " " + c["description"] + " " + cat + " " + " ".join(c.get("repositories", [])))}"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="{paths[i]}"/></svg><div><p class="type">{esc(status)}</p><h3>{esc(c["title"])}</h3><p>{esc(c["description"])}</p><div class="links">{" ".join(action)}</div></div></article>')
        introduction = '<p>Repositories containing source data and supporting documentation for published research.</p>' if cat == 'Source Data & Datasets' else ''
        sections.append(f'<section id="area-{i}" aria-labelledby="heading-{i}"><h2 id="heading-{i}">{esc(cat)} <span>({len(group)})</span></h2>{introduction}<div class="grid">{"".join(entries)}</div></section>')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Andrés García-Medina | Projects & Resources</title>
<meta name="description" content="Browse research code, scientific software, datasets and teaching resources by Andrés García-Medina.">
<link rel="canonical" href="{BASE}"><meta property="og:type" content="website"><meta property="og:title" content="Andrés García-Medina — Projects & Resources"><meta property="og:url" content="{BASE}"><meta property="og:description" content="Research code, scientific software, datasets and teaching resources."><script type="application/ld+json">{schema}</script><link rel="stylesheet" href="portfolio.css"><script defer src="portfolio.js"></script></head>
<body><a class="skip" href="#projects">Skip to projects</a><header><div class="wrap"><h1>{esc(identity["name"])}</h1><p>Projects &amp; Resources</p><p>Explore research code, scientific software, datasets and teaching materials by topic.</p><p>For my background and research interests, visit my academic website. For repository activity and contributions, visit GitHub.</p><div class="identity">{links}</div></div></header>
<nav aria-label="Research areas"><div class="wrap">{''.join(f'<a href="#area-{i}">{esc(cat)}</a>' for i, cat in visible_categories)}</div></nav>
<main id="projects" class="wrap"><label for="search">Search projects and resources</label><input id="search" type="search" placeholder="Search by title, topic or repository…" autocomplete="off"><p id="result-count" role="status">{len(cards)} projects and resources</p>{''.join(sections)}<p id="empty" hidden>No matching projects. Try another search term.</p></main><footer class="wrap"><p>Original public repository catalog · Original resources retain their published language.</p><a href="discovery_report.json">Discovery and validation report</a></footer></body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-failure-test', action='store_true', help='Simulate discovery failure; never replace the index')
    parser.add_argument('--from-report', action='store_true', help='Explicitly reuse the last successful public inventory and inspections; recheck website URLs')
    args = parser.parse_args()
    try:
        if args.api_failure_test:
            raise ConnectionError('Simulated repository API failure')
        overrides = json.loads((ROOT / 'portfolio_overrides.json').read_text())
        if args.from_report:
            snapshot = json.loads((ROOT / 'discovery_report.json').read_text())
            discovered = snapshot.get('public_inventory', snapshot['repositories'])
            repos = [r for r in snapshot['repositories'] if not r['fork'] and r['name'] not in overrides.get('exclude_repositories', [])]
            inventory_source = {'type': 'saved_report', 'discovered_at': snapshot.get('inventory_source', {}).get('discovered_at', snapshot['generated_at'])}
        else:
            discovered = repositories()
            repos = [r for r in discovered if not r['fork'] and r['name'] not in overrides.get('exclude_repositories', [])]
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                repos = list(pool.map(inspect_repo, repos))
            inventory_source = {'type': 'live_github_api', 'discovered_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
        excluded_forks = sum(r['fork'] for r in discovered)
        docs = discover_documents(overrides)
        cards, checks = make_cards(repos, docs, overrides)
        represented = {name for c in cards for name in c.get('repositories', [])}
        assert represented == {r['name'] for r in repos}
        assert all(c['category'] in CATEGORIES for c in cards)
        output = render(cards, overrides)
        Document().feed(output)
        report = {'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'inventory_source': inventory_source, 'public_inventory': [{'name': r['name'], 'fork': r['fork']} for r in discovered], 'public_repositories_discovered': len(discovered), 'original_repositories_discovered': len(discovered) - excluded_forks, 'eligible_repositories': len(repos), 'manually_excluded_repositories': [r['name'] for r in discovered if not r['fork'] and r['name'] in overrides.get('exclude_repositories', [])], 'forked_repositories_excluded': excluded_forks, 'repositories_represented': len(represented), 'standalone_html_documents': len(docs), 'verified_project_websites': sum(x['verified'] and x['role'] == 'project' and x['repository'] != 'agarciam.github.io' for x in checks), 'unavailable_or_unverified_candidates': sum(not x['verified'] for x in checks), 'unified_project_cards': len(cards), 'categories': {cat: sum(c['category'] == cat for c in cards) for cat in CATEGORIES}, 'repositories': repos, 'documents': docs, 'website_checks': checks, 'cards': cards}
        # All discovery and rendering must succeed before touching the previous index.
        (ROOT / 'discovery_report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
        urls = [BASE] + [d['url'] for d in docs] + [x['final_url'] for x in checks if x['verified'] and x['role'] == 'project' and x['final_url'].startswith(BASE)]
        sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{esc(url)}</loc></url>' for url in sorted(set(urls))) + '</urlset>\n'
        (ROOT / 'sitemap.xml').write_text(sitemap)
        (ROOT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n')
        temporary = ROOT / 'index.html.tmp'
        temporary.write_text(output, encoding='utf-8')
        temporary.replace(ROOT / 'index.html')
        print(json.dumps({k: v for k, v in report.items() if k not in ('repositories', 'documents', 'website_checks', 'cards', 'public_inventory')}, indent=2))
    except Exception as exc:
        print(f'Build failed; previous index preserved: {exc}', file=sys.stderr)
        (ROOT / 'build_failure.json').write_text(json.dumps({'error': str(exc), 'previous_index_preserved': True}) + '\n')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
