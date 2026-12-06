#!/usr/bin/env python3
"""Validate catalog integrity, original resources, search and responsive layout."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from build_index import ROOT, BASE, Document, repositories, make_cards


def run():
    from unittest.mock import patch
    batch = [{'name': f'repo-{i}', 'owner': {'login': 'agarciam'}, 'private': False} for i in range(101)]
    with patch('build_index.api', side_effect=[batch[:100], batch[100:], {'public_repos': 101}]) as mocked:
        assert len(repositories()) == 101
        assert 'page=2' in mocked.call_args_list[1].args[0]
    with patch('build_index.api', side_effect=[batch[:1], {'public_repos': 2}]):
        try:
            repositories()
        except ValueError:
            pass
        else:
            raise AssertionError('Incomplete inventory must fail')
    report = json.loads((ROOT / 'discovery_report.json').read_text())
    cards = report['cards']
    names = [n for card in cards for n in card.get('repositories', [])]
    assert len(names) == len(set(names)) == report['eligible_repositories']
    assert set(names) == {r['name'] for r in report['repositories']}
    assert all(not r['fork'] for r in report['repositories'])
    assert all(not c.get('fork') for c in cards)
    assert report['public_repositories_discovered'] == len(names) + report['forked_repositories_excluded'] + len(report['manually_excluded_repositories'])
    with patch('build_index.check_website', side_effect=AssertionError('Fork website must not be checked')):
        assert make_cards([{'name': 'excluded-fork', 'fork': True}], [], {'repositories': {'excluded-fork': {'featured': True}}}) == ([], [])
    excluded = json.loads((ROOT / 'portfolio_overrides.json').read_text()).get('exclude_repositories', [])
    assert not set(names).intersection(excluded)
    assert not any(x['repository'] in excluded for x in report['website_checks'])
    with patch('build_index.check_website', side_effect=AssertionError('Excluded website must not be checked')):
        assert make_cards([{'name': 'excluded-original', 'fork': False}], [], {'exclude_repositories': ['excluded-original'], 'repositories': {'excluded-original': {'featured': True}}}) == ([], [])
    data_cards = [c for c in cards if c['category'] == 'Source Data & Datasets']
    assert data_cards and all(c['resource_type'] == 'Source dataset' and c.get('dataset_url') for c in data_cards)
    covariance = next(c for c in data_cards if 'High-dimensional-covariance-matrix-estimators-on-simulated-portfolios_empirical_data' in c['repositories'])
    assert covariance['featured']
    assert all(c['category'] != 'Source Data & Datasets' for c in cards if set(c.get('repositories', [])).intersection({'lstmgarch_project', 'RMT_statistical_tests', 'sustainability-pca'}))
    docs = report['documents']
    assert all((ROOT / d['path']).is_file() for d in docs)
    for d in docs:
        assert urllib.parse.unquote(d['url'].removeprefix(BASE)) == d['path']
    parsed = Document()
    parsed.feed((ROOT / 'index.html').read_text())
    for url in parsed.links:
        if not urllib.parse.urlsplit(url).scheme and not url.startswith('#'):
            assert (ROOT / urllib.parse.unquote(url)).exists(), url
    ET.parse(ROOT / 'sitemap.xml')
    original = subprocess.check_output(['git', '-c', 'core.quotepath=false', 'ls-files', '*.html', '*.png'], cwd=ROOT).decode().splitlines()
    for name in original:
        if name == 'index.html':
            continue
        assert subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT) == (ROOT / name).read_bytes(), name
    digest = hashlib.sha256((ROOT / 'index.html').read_bytes()).hexdigest()
    import sys
    failure = subprocess.run([sys.executable, str(ROOT / 'build_index.py'), '--api-failure-test'], capture_output=True)
    assert failure.returncode == 1
    assert hashlib.sha256((ROOT / 'index.html').read_bytes()).hexdigest() == digest
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    browser_result = 'not available'
    if chrome:
        test = '''<!doctype html><meta charset="utf-8"><iframe id="frame" style="width:1200px;height:900px" src="INDEX"></iframe><pre id="result">PENDING</pre><script>
        frame.onload=()=>{try{const w=frame.contentWindow,d=w.document;const assert=(x,m)=>{if(!x)throw Error(m)};
        assert(d.querySelectorAll('.card').length===EXPECTED,'card count');
        assert(w.getComputedStyle(d.querySelector('.grid')).gridTemplateColumns.split(' ').length===2,'desktop columns');
        const checkFilledRows=()=>d.querySelectorAll('main section:not([hidden]) .grid').forEach(grid=>{const visible=[...grid.querySelectorAll('.card')].filter(c=>!c.hidden);if(visible.length%2){assert(Math.abs(visible.at(-1).getBoundingClientRect().width-grid.getBoundingClientRect().width)<2,'unfilled final row')}});
        checkFilledRows();
        const input=d.querySelector('#search'); input.value='LSTM';input.dispatchEvent(new w.Event('input'));
        assert([...d.querySelectorAll('.card')].filter(c=>!c.hidden).length===1,'search matching');
        checkFilledRows();
        input.value='Python';input.dispatchEvent(new w.Event('input'));checkFilledRows();
        input.value='zzzznomatch';input.dispatchEvent(new w.Event('input'));assert(!d.querySelector('#empty').hidden,'empty search');
        input.value='';input.dispatchEvent(new w.Event('input'));frame.style.width='390px';
        setTimeout(()=>{try{assert(w.getComputedStyle(d.querySelector('.grid')).gridTemplateColumns.split(' ').length===1,'mobile columns');assert(d.documentElement.scrollWidth<=w.innerWidth,'mobile overflow');result.textContent='PASS: desktop, mobile, search, empty state'}catch(e){result.textContent='FAIL: '+e.message}},100);
        }catch(e){result.textContent='FAIL: '+e.message}};</script>'''.replace('INDEX', (ROOT / 'index.html').as_uri()).replace('EXPECTED', str(len(cards)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.html'; path.write_text(test)
            cmd = [chrome, '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', '--virtual-time-budget=5000', '--dump-dom', path.as_uri()]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
            assert '<pre id="result">PASS:' in result.stdout, result.stdout[-2500:]
            browser_result = 'PASS: desktop two columns; mobile one column, no overflow; filled odd rows before and after search; matching and empty search'
    result = {'pagination':'passed: 101 repositories across two pages; incomplete discovery rejected', 'repository_coverage':f'{len(names)}/{report["eligible_repositories"]}; no duplicate repositories', 'fork_exclusion':'passed: no fork cards or website checks; overrides cannot include forks', 'manual_exclusions':'passed: excluded repositories have no cards or website checks', 'source_data_section':'passed: data-only repository classified once; code projects retain research categories', 'documents':f'{len(docs)}; filenames and encoding valid', 'original_documents_and_images':'unchanged against HEAD', 'internal_links':'passed', 'sitemap_xml':'passed', 'api_failure_preserves_index':'passed', 'browser':browser_result, 'html_check':'Python HTMLParser and Chrome DOM parsing; not a W3C conformance certification', 'w3c_html_validation':json.loads((ROOT / 'html_validation.json').read_text()), 'missing_document_dependencies':{d['path']:d['missing_dependencies'] for d in docs if d['missing_dependencies']}}
    (ROOT / 'validation_report.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    run()
