"""Run with: .venv/bin/python -m unittest discover -s tests -v"""
import copy
import http.client
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from zipfile import ZipFile

import name_lookup
import names
import profiles
import profile_ui
import tag_ui

ROOT = Path(__file__).resolve().parents[1]
FETCHED = {'entries': [{'etymology': 'From a Germanic root.', 'definitions': ['A female given name.']}],
           'source_url': 'https://en.wiktionary.org/wiki/Emma#English', 'revision_id': 123,
           'revision_url': 'https://en.wiktionary.org/w/index.php?oldid=123#English',
           'attribution': 'Wiktionary contributors', 'license': 'CC BY-SA 4.0'}


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='name profiles ')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'names.db'
        with sqlite3.connect(self.path) as db:
            db.executescript('''CREATE TABLE names(year INTEGER, name TEXT, sex TEXT, count INTEGER);
                INSERT INTO names VALUES
                (2000,'Emma','F',10),(2000,'Ava','F',10),
                (2010,'Emma','F',20),(2010,'Ava','F',40),
                (2020,'Emma','F',10),(2020,'Ava','F',10),(2021,'Ava','F',5),
                (2000,'Liam','M',15),(2010,'Liam','M',30);
                CREATE TABLE totals AS SELECT year,sex,sum(count) total FROM names GROUP BY year,sex;
                CREATE INDEX idx_name ON names(name COLLATE NOCASE,sex,year);''')
        profiles.initialize(self.path)
        self.patcher = patch.object(names, 'DB', str(self.path))
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_peaks_ties_and_missing_latest_year(self):
        result = names.popularity_summary('emma', 'F')
        self.assertEqual(result['count_peak'], {'value': 20, 'years': [2010]})
        self.assertEqual(result['share_peak'], {'value': 500000, 'years': [2000, 2020]})
        self.assertEqual(result['best_rank'], {'value': 1, 'years': [2000, 2020]})
        self.assertEqual(result['total_births'], 40)
        self.assertIsNone(result['latest'])
        self.assertEqual(result['last_recorded'], 2020)
        self.assertIsNone(names.popularity_summary('Emma', 'B')['best_rank'])
        self.assertIsNone(names.popularity_summary('Notaname', 'F'))
        self.assertEqual(names.percentage_label(11384.5), '1.14%')
        self.assertEqual(names.percentage_label(5), '0.0005%')
        for metric in ('percent', 'per_million'):
            fig, _ = names.trend_fig(['Emma'], 'F', metric, 2000, 2021)
            self.assertEqual(fig.axes[0].lines[0].get_ydata()[0], 50)
            self.assertEqual(fig.axes[0].get_ylabel(), 'Share of births (%)')

    def test_multiple_origins_inverse_relations_and_uncertainty(self):
        self.assertEqual(len(profiles.get_profile(self.path, 'noah')['origins']), 2)
        self.assertEqual(profiles.get_profile(self.path, 'ATHENA')['origins'][0]['certainty'], 'uncertain')
        william = profiles.get_profile(self.path, 'William')
        self.assertIn('Liam', [r['name'] for r in william['incoming']])
        self.assertTrue(all(r['source_id'] in william['sources'] for r in william['incoming']))

    def test_full_names_and_sibling_nicknames_keep_direction_and_provenance(self):
        liam = profiles.get_profile(self.path, 'Liam')
        groups = liam['relationships']
        self.assertEqual([r['name'] for r in groups['full_names']], ['William'])
        self.assertIn('Bill', [r['name'] for r in groups['siblings']])
        self.assertNotIn('William', [r['name'] for r in groups['siblings']])
        bill = next(r for r in groups['siblings'] if r['name'] == 'Bill')
        self.assertEqual(bill['via'], ['William'])
        self.assertEqual(set(bill['source_ids']), {'btn-liam', 'btn-william'})
        self.assertTrue(all(s in liam['sources'] for s in bill['source_ids']))
        reverse = profiles.get_profile(self.path, 'bill')
        self.assertEqual(reverse['summary'], '')
        self.assertEqual([r['name'] for r in reverse['relationships']['full_names']], ['William'])
        self.assertIn('Liam', [r['name'] for r in reverse['relationships']['siblings']])

    def test_multiple_full_names_variants_and_counterparts_stay_separate(self):
        alex = profiles.get_profile(self.path, 'Alex')['relationships']
        self.assertEqual([r['name'] for r in alex['full_names']], ['Alexander', 'Alexandra'])
        self.assertIn('Xander', [r['name'] for r in alex['siblings']])
        sofia = profiles.get_profile(self.path, 'Sofia')['relationships']
        self.assertEqual([r['name'] for r in sofia['variants']], ['Sophia'])
        self.assertEqual(sofia['full_names'], [])
        theodora = profiles.get_profile(self.path, 'Theodora')['relationships']
        self.assertEqual([r['name'] for r in theodora['masculine']], ['Theodore'])
        self.assertEqual(theodora['full_names'], [])
        charles = profiles.get_profile(self.path, 'Charles')['relationships']
        self.assertEqual([r['name'] for r in charles['feminine']], ['Charlotte'])

    def test_equivalent_forward_and_reverse_records_merge_sources_without_duplicate_names(self):
        with profiles.connect(self.path) as db:
            db.execute('''INSERT INTO name_relations(name,related_name,kind,notes,source_id)
                VALUES ('William','Liam','diminutive','Also a nickname','btn-william')''')
        profile = profiles.get_profile(self.path, 'Liam')
        full = profile['relationships']['full_names']
        self.assertEqual(len(full), 1)
        self.assertEqual(set(full[0]['source_ids']), {'btn-liam', 'btn-william'})
        panel = profile_ui.relationship_panel(profiles.get_profile(self.path, 'William'))
        self.assertEqual(panel.count('>Liam</a>'), 1)

    def test_spelling_recommendations_respect_sex_exclusions_and_evidence_threshold(self):
        with profiles.connect(self.path) as db:
            db.executemany('INSERT INTO names VALUES (2020,?,?,?)', [
                ('Alex','M',100), ('Alec','M',500), ('Alexa','F',600),
                ('Alexi','M',120), ('Alix','M',90), ('Aless','M',3)])
        suggestions = names.similar_spellings('Alex', 'M')
        self.assertIn('Alec', suggestions)
        self.assertIn('Alexi', suggestions)
        self.assertTrue({'Alex','Alexa','Alix','Aless'}.isdisjoint(suggestions))
        self.assertNotIn('Alec', names.similar_spellings('Alex', 'M', exclude=['ALEC']))
        self.assertEqual(names.similar_spellings('A'), [])

    def test_relationship_ui_explains_possible_full_names_and_similarity_basis(self):
        profile = profiles.get_profile(self.path, 'Liam')
        panel = profile_ui.relationship_panel(profile)
        self.assertIn('简称来源／可能的全称', panel)
        self.assertIn('Liam 可以是', panel)
        self.assertIn('name=William', panel)
        similar = profile_ui.similar_panel(profile, 'M')
        self.assertIn('共享全称的其他简称／昵称', similar)
        self.assertIn('name=Bill', similar)
        self.assertIn('都可以是', similar)
        unknown = profile_ui.relationship_panel(profiles.get_profile(self.path, 'Unknownname'))
        self.assertIn('暂未收录有出处', unknown)

    def test_cached_read_and_failed_refresh_preserve_content(self):
        with patch('name_lookup.fetch_name', return_value=copy.deepcopy(FETCHED)) as fetch:
            self.assertEqual(name_lookup.lookup_and_cache(self.path, 'emma'), 'ok')
            self.assertEqual(name_lookup.lookup_and_cache(self.path, 'EMMA'), 'cached')
            fetch.assert_called_once_with('Emma')
        with patch('name_lookup.fetch_name', side_effect=LookupError('Network unavailable')):
            self.assertEqual(name_lookup.lookup_and_cache(self.path, 'Emma', force=True), 'error')
        cached = profiles.get_profile(self.path, 'Emma')['online']
        self.assertEqual(cached['content']['entries'], FETCHED['entries'])
        self.assertEqual(cached['status'], 'error')
        self.assertTrue(cached['retrieved_at'])

    def test_not_found_does_not_invent_a_profile(self):
        with patch('name_lookup.fetch_name', return_value=None) as fetch:
            self.assertEqual(name_lookup.lookup_and_cache(self.path, 'Zzyzx'), 'not_found')
            self.assertEqual(name_lookup.lookup_and_cache(self.path, 'Zzyzx'), 'not_found')
            fetch.assert_called_once()
        profile = profiles.get_profile(self.path, 'Zzyzx')
        self.assertEqual(profile['summary'], '')
        self.assertEqual(profile['origins'], [])
        self.assertEqual(profile['online']['content'], {})

    def test_initialize_and_rebuild_preserve_metadata(self):
        with patch('name_lookup.fetch_name', return_value=copy.deepcopy(FETCHED)):
            name_lookup.lookup_and_cache(self.path, 'Emma')
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE name_profiles SET summary='Custom local note' WHERE name='Emma'")
            db.execute("INSERT INTO name_tags VALUES ('custom', '自定义测试', 'culture', 'Local label')")
            db.execute("INSERT INTO name_profile_tags VALUES ('Emma', 'custom', 'btn-emma', 'Custom tag note')")
        profiles.initialize(self.path)
        self.assertEqual(profiles.get_profile(self.path, 'Emma')['summary'], 'Custom local note')
        archive, rebuilt = Path(self.temp.name) / 'input.zip', Path(self.temp.name) / 'rebuilt.db'
        with ZipFile(archive, 'w') as z:
            z.writestr('yob2000.txt', 'Emma,F,10\nLiam,M,15\n')
        subprocess.run([sys.executable, str(ROOT / 'build_db.py'), str(archive), str(rebuilt),
                        '--preserve-profiles-from', str(self.path)], check=True, capture_output=True)
        profile = profiles.get_profile(rebuilt, 'Emma')
        self.assertEqual(profile['summary'], 'Custom local note')
        self.assertEqual(profile['online']['content']['entries'], FETCHED['entries'])
        self.assertIn('custom', [tag['id'] for tag in profile['tags']])
        self.assertEqual(next(t['notes'] for t in profile['tags'] if t['id'] == 'custom'), 'Custom tag note')
        self.assertEqual([r['name'] for r in profiles.get_profile(rebuilt, 'Emmy')['relationships']['full_names']], ['Emma'])
        with sqlite3.connect(rebuilt) as db:
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_render_is_offline_and_escapes_untrusted_content(self):
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE name_profiles SET summary='<script>alert(1)</script>' WHERE name='Emma'")
        with patch('name_lookup.fetch_name', side_effect=AssertionError('GET must not fetch')):
            _, body = profile_ui.render({'name': ['Emma'], 'sex': ['F']}, lambda fig: '<img alt="test">')
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', body)
        self.assertIn('联网补充资料', body)
        self.assertIn('2021 年没有公开记录', body)
        self.assertIn('50.00%', body)
        self.assertNotIn('／百万', body)
        _, unknown = profile_ui.render({'name': ['Unknownname']}, lambda fig: '')
        self.assertIn('中文背景资料尚未收录', unknown)
        _, invalid = profile_ui.render({'name': ['<script>']}, lambda fig: '')
        self.assertIn('role="alert"', invalid)

    def test_html_parser_keeps_given_name_english_only_and_excludes_quotes(self):
        markup = '''<h2>English</h2><h3>Etymology 1</h3><p>A common noun origin.</p>
            <h4>Noun</h4><ol><li>A tool.</li></ol>
            <h3>Etymology 2</h3><p>From <i>root</i>.<sup><a>1</a></sup></p>
            <h4>Proper noun</h4><ol><li>A female <b>given name</b>.
            <ul><li><div class="citation-whole">Citation metadata<dl><dd>Long quotation<br/></dd></dl></div></li></ul></li></ol>
            <h2>French</h2><h3>Etymology</h3><p>Wrong language.</p><h3>Proper noun</h3><ol><li>A given name.</li></ol>'''
        self.assertEqual(name_lookup.extract_entries(markup), [{'etymology': 'From root.', 'definitions': ['A female given name.']}])
        self.assertEqual(name_lookup.extract_entries('<h2>English</h2><h3>Proper noun</h3><ol><li>A surname.</li></ol>'), [])

    def test_fetch_handles_api_errors_and_timeouts(self):
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, json.dumps({'error': {'code': 'missingtitle'}}), '')):
            self.assertIsNone(name_lookup.fetch_name('Unknownname'))
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('curl', 15)):
            with self.assertRaises(LookupError):
                name_lookup.fetch_name('Emma')
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, '<html>not json</html>', '')):
            with self.assertRaises(LookupError):
                name_lookup.fetch_name('Emma')

    def test_tag_filters_all_any_exclude_and_sources(self):
        result = profiles.browse_by_tags(self.path, include=['religion', 'biblical', 'religion'])
        self.assertEqual([r['name'] for r in result['rows']], ['Elizabeth', 'Noah'])
        result = profiles.browse_by_tags(self.path, include=['greek_myth', 'nature'])
        self.assertEqual([r['name'] for r in result['rows']], ['Daphne', 'Iris'])
        result = profiles.browse_by_tags(self.path, include=['greek_myth', 'roman_myth'], match='any')
        self.assertEqual([r['name'] for r in result['rows']], ['Athena', 'Aurora', 'Daphne', 'Iris'])
        result = profiles.browse_by_tags(self.path, include=['religion'], exclude=['biblical'])
        self.assertEqual([r['name'] for r in result['rows']], ['Theodore'])
        noah = profiles.get_profile(self.path, 'NOAH')
        self.assertEqual({t['id'] for t in noah['tags']}, {'religion', 'biblical', 'hebrew'})
        self.assertTrue(all(t['source_id'] in noah['sources'] for t in noah['tags']))

    def test_tag_filters_validate_input_and_literal_search(self):
        self.assertEqual(profiles.browse_by_tags(self.path, query='LIAM')['rows'][0]['name'], 'Liam')
        self.assertEqual(profiles.browse_by_tags(self.path, query='%')['total'], 0)
        self.assertEqual(profiles.browse_by_tags(self.path, query="' OR 1=1--")['total'], 0)
        self.assertEqual(profiles.browse_by_tags(self.path, include=['religion'], exclude=['religion'])['total'], 0)
        self.assertEqual([r['name'] for r in profiles.browse_by_tags(self.path, include=['germanic'], sex='M')['rows']], ['Liam'])
        for args in ({'include': ['unknown']}, {'match': 'invalid'}, {'sex': 'invalid'}, {'page': 0}):
            with self.assertRaises(ValueError):
                profiles.browse_by_tags(self.path, **args)
        _, error = tag_ui.render({'include': ['unknown']})
        self.assertIn('包含未知标签', error)

    def test_unlabeled_names_are_not_treated_as_without_religion(self):
        with profiles.connect(self.path) as db:
            db.execute("INSERT INTO name_profiles(name) VALUES ('Unlabeled')")
        result = profiles.browse_by_tags(self.path, exclude=['religion'])
        self.assertNotIn('Unlabeled', [r['name'] for r in result['rows']])
        profile = profiles.get_profile(self.path, 'Unlabeled')
        self.assertEqual(profile['tags'], [])
        _, body = profile_ui.render({'name': ['Unlabeled']}, lambda fig: '')
        self.assertIn('未标注不代表没有某种背景', body)

    def test_catalog_without_tags_preserves_existing_labels(self):
        catalog = Path(self.temp.name) / 'legacy.json'
        catalog.write_text(json.dumps({'sources': [], 'profiles': [
            {'name': 'Emma', 'summary': 'Updated description', 'sources': []}]}))
        before = profiles.get_profile(self.path, 'Emma')['tags']
        profiles.initialize(self.path, catalog_path=catalog)
        self.assertEqual(profiles.get_profile(self.path, 'Emma')['tags'], before)

    def test_tag_browse_pagination_preserves_selected_filters(self):
        with profiles.connect(self.path) as db:
            for char in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
                name = 'Fixture' + char
                db.execute('INSERT INTO name_profiles(name,summary) VALUES (?,?)', (name, 'Fixture'))
                db.execute('INSERT INTO name_profile_tags VALUES (?,?,?,?)', (name, 'germanic', 'btn-emma', 'Fixture'))
        result = profiles.browse_by_tags(self.path, include=['germanic'], exclude=['religion'], query='Fixture', page=2)
        self.assertEqual(result['total'], 26)
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['pages'], 2)
        _, body = tag_ui.render({'include': ['germanic'], 'exclude': ['religion'], 'q': ['Fixture']})
        for expected in ('page=2', 'include=germanic', 'exclude=religion', 'q=Fixture'):
            self.assertIn(expected, body)
        self.assertIn('下一页', body)
        form, body = tag_ui.render({'include': ['greek_myth', 'nature']})
        self.assertIn('找到 2 个名字', body)
        self.assertIn('name=Daphne', body)
        self.assertIn('name=Iris', body)
        self.assertIn('aria-label="包含希腊神话" checked', form)
    def test_http_lookup_requires_post_and_rejects_cross_site_submission(self):
        import app
        from http.server import HTTPServer
        with HTTPServer(('127.0.0.1', 0), app.H) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                client = http.client.HTTPConnection(*server.server_address, timeout=10)
                with patch('name_lookup.fetch_name', return_value=copy.deepcopy(FETCHED)) as fetch:
                    client.request('GET', '/?mode=profile&name=Emma&sex=F')
                    response = client.getresponse()
                    self.assertEqual(response.status, 200)
                    response.read()
                    fetch.assert_not_called()
                    body = urlencode({'name': 'Emma', 'sex': 'F'})
                    client.request('POST', '/lookup', body, {'Origin': 'https://example.org', 'Content-Type': 'application/x-www-form-urlencoded'})
                    response = client.getresponse()
                    self.assertEqual(response.status, 403)
                    response.read()
                    fetch.assert_not_called()
                    client.request('POST', '/lookup', body, {'Content-Type': 'application/x-www-form-urlencoded'})
                    response = client.getresponse()
                    self.assertEqual(response.status, 303)
                    self.assertIn('lookup=ok', response.getheader('Location'))
                    response.read()
                    fetch.assert_called_once_with('Emma')
                client.close()
            finally:
                server.shutdown()
                worker.join(timeout=3)


if __name__ == '__main__':
    unittest.main()
