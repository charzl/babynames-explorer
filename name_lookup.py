"""Fetch English given-name etymologies from Wiktionary; cache plain text, never HTML."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import re
import subprocess
from urllib.parse import quote, urlencode

import profiles

USER_AGENT = 'BabyNamesExplorer/1.0 (https://github.com/charzl/babynames-explorer)'
LICENSE_URL = 'https://creativecommons.org/licenses/by-sa/4.0/'


class EntryParser(HTMLParser):
    """Collect headings/paragraphs/definitions, excluding quotations and HTML code."""
    VOID = {'br', 'hr', 'img', 'input', 'meta', 'link', 'wbr', 'source', 'area', 'col', 'embed', 'param'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.capture = None
        self.depth = 0
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag not in self.VOID:
                self.skip += 1
            return
        classes = dict(attrs).get('class', '').split()
        if (tag in {'script', 'style', 'table', 'dl', 'blockquote', 'sup'}
                or set(classes) & {'mw-editsection', 'citation-whole', 'h-quotation', 'h-usage-example'}
                or (self.capture and self.capture[0] == 'li' and tag in {'ul', 'ol'})):
            self.skip = 1
            return
        if self.capture:
            if tag not in self.VOID:
                self.depth += 1
            if tag == 'br':
                self.capture[1].append(' ')
        elif tag in {'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li'}:
            self.capture = [tag, []]
            self.depth = 1

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= 1
            return
        if self.capture and tag not in self.VOID:
            self.depth -= 1
            if self.depth == 0:
                text = re.sub(r'\s+', ' ', ''.join(self.capture[1])).strip()
                if text:
                    self.blocks.append((self.capture[0], text))
                self.capture = None

    def handle_data(self, data):
        if self.capture and not self.skip:
            self.capture[1].append(data)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)


def extract_entries(markup):
    parser = EntryParser()
    parser.feed(markup)
    entries, etymology, definitions = [], [], []
    english, section = False, ''

    def finish():
        if definitions:
            entries.append({'etymology': ' '.join(etymology), 'definitions': definitions.copy()})

    for tag, text in parser.blocks:
        if tag == 'h2':
            if english:
                finish()
            english = text == 'English'
            etymology, definitions, section = [], [], ''
        elif english and tag.startswith('h'):
            if text.startswith('Etymology'):
                finish()
                etymology, definitions, section = [], [], 'etymology'
            else:
                section = 'definitions' if text == 'Proper noun' else ''
        elif english and section == 'etymology' and tag == 'p':
            etymology.append(text)
        elif english and section == 'definitions' and tag == 'li' and re.search(r'\bgiven name\b', text, re.I):
            definitions.append(text)
    if english:
        finish()

    # Store short excerpts, not whole dictionary pages or literary quotations.
    budget, output = 180, []
    for entry in entries[:4]:
        if budget <= 0:
            break
        def excerpt(text, limit):
            nonlocal budget
            words = text.split()
            size = min(limit, budget)
            budget -= min(len(words), size)
            return ' '.join(words[:size]) + (' …' if len(words) > size else '')
        etym = excerpt(entry['etymology'], 65)
        defs = []
        for definition in entry['definitions'][:2]:
            if budget > 0:
                defs.append(excerpt(definition, 30))
        if defs:
            output.append({'etymology': etym, 'definitions': defs})
    return output


def fetch_name(name):
    params = {'action': 'parse', 'page': name, 'prop': 'text|revid',
              'redirects': 1, 'format': 'json', 'formatversion': 2, 'maxlag': 5}
    url = 'https://en.wiktionary.org/w/api.php?' + urlencode(params)
    # curl uses the OS certificate store on macOS; no API key or new Python dependency.
    try:
        result = subprocess.run([
            'curl', '--silent', '--show-error', '--fail', '--location', '--proto', '=https',
            '--connect-timeout', '5', '--max-time', '12', '--max-filesize', '2000000',
            '--user-agent', USER_AGENT, url,
        ], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LookupError('无法连接在线词典，请检查网络及 curl，已有本地资料仍可查看。') from exc
    if result.returncode:
        raise LookupError('在线词典暂时不可用或请求被拒绝，请稍后再试。')
    try:
        payload = json.loads(result.stdout)
        if 'error' in payload:
            if payload['error']['code'] == 'missingtitle':
                return None
            raise LookupError('在线词典暂时无法处理查询，请稍后再试。')
        parsed = payload['parse']
        entries = extract_entries(parsed['text'])
        if not entries:
            return None
        revision = int(parsed['revid'])
        title = parsed['title']
    except (ValueError, KeyError, TypeError) as exc:
        raise LookupError('在线词典返回了无法识别的内容，请稍后再试。') from exc
    return {'entries': entries, 'title': title, 'language': 'en',
            'source_url': 'https://en.wiktionary.org/wiki/' + quote(title, safe='') + '#English',
            'revision_id': revision,
            'revision_url': f'https://en.wiktionary.org/w/index.php?oldid={revision}#English',
            'attribution': 'Wiktionary contributors', 'license': 'CC BY-SA 4.0', 'license_url': LICENSE_URL}


def lookup_and_cache(path, name, force=False):
    profile = profiles.get_profile(path, name)
    name, cached = profile['name'], profile['online']
    if cached and not force:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(cached['checked_at'])
        if cached['retrieved_at'] and age < timedelta(days=30):
            return 'cached'
        if not cached['retrieved_at'] and age < timedelta(minutes=5):
            return cached['status']
    error = ''
    try:
        fetched = fetch_name(name)
        status = 'ok' if fetched else 'not_found'
    except LookupError as exc:
        fetched, status, error = None, 'error', str(exc)
    stamp = profiles.now()
    with closing(profiles.connect(path)) as db, db:
        db.execute('INSERT OR IGNORE INTO name_profiles(name) VALUES (?)', (name,))
        if fetched:
            db.execute('''INSERT INTO name_online_cache
                (name,content_json,source_url,revision_id,retrieved_at,checked_at,status)
                VALUES (?,?,?,?,?,?,'ok') ON CONFLICT(name) DO UPDATE SET
                content_json=excluded.content_json, source_url=excluded.source_url,
                revision_id=excluded.revision_id, retrieved_at=excluded.retrieved_at,
                checked_at=excluded.checked_at, status='ok', error='' ''',
                (name, json.dumps(fetched, ensure_ascii=False), fetched['source_url'], fetched['revision_id'], stamp, stamp))
        else:
            # A failed refresh must not erase a previous successful lookup.
            db.execute('''INSERT INTO name_online_cache (name,checked_at,status,error)
                VALUES (?,?,?,?) ON CONFLICT(name) DO UPDATE SET
                checked_at=excluded.checked_at, status=excluded.status, error=excluded.error''',
                (name, stamp, status, error))
    return status
