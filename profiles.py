"""Offline name profiles, attributed sources, and persistent online-cache storage."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import unicodedata
from urllib.parse import urlsplit
from name_relations import relationship_groups

HERE = Path(__file__).resolve().parent
CATALOG = HERE / 'catalog' / 'names.json'
TABLES = (
    'name_profiles', 'name_sources', 'name_profile_sources', 'name_origins',
    'name_relations', 'name_stories', 'name_online_cache', 'name_catalog_imports',
    'name_tags', 'name_profile_tags',
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def clean_name(value):
    value = unicodedata.normalize('NFC', ' '.join(value.split()))
    if not 1 <= len(value) <= 64 or not any(c.isalpha() for c in value):
        raise ValueError('请输入 1–64 个字符的名字。')
    if any(not (c.isalpha() or c in " '-’") for c in value):
        raise ValueError('名字只能包含字母、空格、连字符或撇号。')
    return value


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def import_catalog(db, path=CATALOG):
    """Import changed catalogs transactionally; leave other names/cache untouched."""
    path = Path(path)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    key = 'bundled' if path.resolve() == CATALOG.resolve() else str(path.resolve())
    previous = db.execute('SELECT digest FROM name_catalog_imports WHERE catalog=?', (key,)).fetchone()
    if previous and previous[0] == digest:
        return
    catalog = json.loads(raw)
    stamp = now()
    for tag in catalog.get('tags', []):
        db.execute('''INSERT INTO name_tags VALUES (?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET label=excluded.label,
            category=excluded.category, description=excluded.description''',
            (tag['id'], tag['label'], tag['category'], tag.get('description', '')))
    for source in catalog['sources']:
        if urlsplit(source['url']).scheme not in ('http', 'https'):
            raise ValueError('Source URLs must use http or https.')
        db.execute('''INSERT INTO name_sources VALUES (?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title,
            url=excluded.url, accessed_on=excluded.accessed_on''',
            (source['id'], source['title'], source['url'], source['accessed_on']))
    for profile in catalog['profiles']:
        name = clean_name(profile['name'])
        db.execute('''INSERT INTO name_profiles VALUES (?,?,?)
            ON CONFLICT(name) DO UPDATE SET summary=excluded.summary, updated_at=excluded.updated_at''',
            (name, profile['summary'], stamp))
        for table in ('name_origins', 'name_relations', 'name_stories', 'name_profile_sources'):
            db.execute(f'DELETE FROM {table} WHERE name=? COLLATE NOCASE', (name,))
        for source_id in profile['sources']:
            db.execute('INSERT INTO name_profile_sources VALUES (?,?)', (name, source_id))
        for origin in profile.get('origins', []):
            db.execute('''INSERT INTO name_origins
                (name,language,root,meaning,notes,certainty,source_id) VALUES (?,?,?,?,?,?,?)''',
                (name, origin['language'], origin.get('root', ''), origin['meaning'],
                 origin.get('notes', ''), origin.get('certainty', 'supported'), origin['source']))
        for relation in profile.get('relations', []):
            db.execute('''INSERT INTO name_relations
                (name,related_name,kind,notes,source_id) VALUES (?,?,?,?,?)''',
                (name, clean_name(relation['name']), relation['kind'], relation.get('notes', ''), relation['source']))
        for story in profile.get('stories', []):
            db.execute('''INSERT INTO name_stories
                (name,category,title,body,source_id) VALUES (?,?,?,?,?)''',
                (name, story['category'], story['title'], story['body'], story['source']))
        # Older/custom catalogs without a tags field must not erase existing labels.
        if 'tags' in profile:
            db.execute('DELETE FROM name_profile_tags WHERE name=? COLLATE NOCASE', (name,))
            for tag in profile['tags']:
                db.execute('''INSERT INTO name_profile_tags (name,tag_id,source_id,notes)
                    VALUES (?,?,?,?)''', (name, tag['tag'], tag['source'], tag.get('notes', '')))
    db.execute('INSERT OR REPLACE INTO name_catalog_imports VALUES (?,?,?)', (key, digest, stamp))


def initialize(path, previous_db=None, catalog_path=CATALOG):
    """Create tables in old installations or carry metadata into a rebuilt database."""
    with closing(connect(path)) as db:
        db.executescript((HERE / 'profile_schema.sql').read_text())
        with db:
            if previous_db and Path(previous_db).is_file() and Path(previous_db).resolve() != Path(path).resolve():
                uri = Path(previous_db).resolve().as_uri() + '?mode=ro'
                with closing(sqlite3.connect(uri, uri=True)) as previous:
                    existing = {r[0] for r in previous.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    for table in TABLES:
                        if table not in existing:
                            continue
                        for row in previous.execute(f'SELECT * FROM {table}'):
                            placeholders = ','.join('?' for _ in row)
                            db.execute(f'INSERT INTO {table} VALUES ({placeholders})', row)
            import_catalog(db, catalog_path)


def get_profile(path, name):
    name = clean_name(name)
    with closing(connect(path)) as db:
        base = db.execute('SELECT * FROM name_profiles WHERE name=? COLLATE NOCASE', (name,)).fetchone()
        if base:
            name = base['name']
        else:
            observed = db.execute('SELECT name FROM names WHERE name=? COLLATE NOCASE LIMIT 1', (name,)).fetchone()
            name = observed[0] if observed else name[0].upper() + name[1:]
        result = dict(base) if base else {'name': name, 'summary': '', 'updated_at': ''}
        for label, table in (('origins', 'name_origins'), ('relations', 'name_relations'), ('stories', 'name_stories')):
            result[label] = [dict(r) for r in db.execute(f'SELECT * FROM {table} WHERE name=? COLLATE NOCASE ORDER BY id', (name,))]
        # Relationships are directional: William shows Liam as its short form, too.
        result['incoming'] = [dict(r) for r in db.execute('''SELECT * FROM name_relations
            WHERE related_name=? COLLATE NOCASE ORDER BY name, kind''', (name,))]
        result['relationships'] = relationship_groups(db, name, result['relations'], result['incoming'])
        result['tags'] = [dict(r) for r in db.execute('''SELECT t.*, pt.source_id, pt.notes
            FROM name_profile_tags pt JOIN name_tags t ON t.id=pt.tag_id
            WHERE pt.name=? COLLATE NOCASE ORDER BY t.category, t.id''', (name,))]
        source_ids = {r[0] for r in db.execute('SELECT source_id FROM name_profile_sources WHERE name=? COLLATE NOCASE', (name,))}
        for field in ('origins', 'relations', 'stories', 'incoming', 'tags'):
            source_ids.update(r['source_id'] for r in result[field])
        for group in result['relationships'].values():
            for relation in group:
                source_ids.update(relation['source_ids'])
        result['sources'] = {r['id']: dict(r) for r in db.execute('SELECT * FROM name_sources') if r['id'] in source_ids}
        row = db.execute('SELECT * FROM name_online_cache WHERE name=?', (name,)).fetchone()
        result['online'] = dict(row) if row else None
        if result['online']:
            result['online']['content'] = json.loads(row['content_json'])
        return result


def catalog_names(path):
    with closing(connect(path)) as db:
        return [r[0] for r in db.execute("SELECT name FROM name_profiles WHERE summary<>'' ORDER BY name")]


def list_tags(path):
    with closing(connect(path)) as db:
        return [dict(r) for r in db.execute('''SELECT t.*, COUNT(pt.name) AS count
            FROM name_tags t LEFT JOIN name_profile_tags pt ON pt.tag_id=t.id
            GROUP BY t.id ORDER BY t.category, t.id''')]


def browse_by_tags(path, include=(), exclude=(), match='all', query='', sex='B', page=1, page_size=24):
    """Filter labeled profiles; unlabeled names are not assumed to lack a background."""
    include, exclude = sorted(set(include)), sorted(set(exclude))
    known = {t['id'] for t in list_tags(path)}
    if not set(include + exclude) <= known:
        raise ValueError('包含未知标签，请重新选择。')
    if match not in ('all', 'any') or sex not in ('B', 'F', 'M'):
        raise ValueError('请选择有效的匹配方式和性别。')
    if page < 1 or not 1 <= page_size <= 100 or len(query) > 64:
        raise ValueError('页码、每页数量或搜索内容无效。')
    conditions = ['EXISTS (SELECT 1 FROM name_profile_tags pt WHERE pt.name=p.name)']
    params = []
    if include:
        ph = ','.join('?' for _ in include)
        if match == 'all':
            conditions.append(f'''(SELECT COUNT(*) FROM name_profile_tags pt
                WHERE pt.name=p.name AND pt.tag_id IN ({ph}))=?''')
            params.extend([*include, len(include)])
        else:
            conditions.append(f'''EXISTS (SELECT 1 FROM name_profile_tags pt
                WHERE pt.name=p.name AND pt.tag_id IN ({ph}))''')
            params.extend(include)
    if exclude:
        ph = ','.join('?' for _ in exclude)
        conditions.append(f'''NOT EXISTS (SELECT 1 FROM name_profile_tags pt
            WHERE pt.name=p.name AND pt.tag_id IN ({ph}))''')
        params.extend(exclude)
    if query:
        escaped = query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        conditions.append("p.name LIKE ? ESCAPE '\\'")
        params.append('%' + escaped + '%')
    if sex != 'B':
        conditions.append('EXISTS (SELECT 1 FROM names n WHERE n.name=p.name COLLATE NOCASE AND n.sex=?)')
        params.append(sex)
    where = ' AND '.join(conditions)
    with closing(connect(path)) as db:
        total = db.execute('SELECT COUNT(*) FROM name_profiles p WHERE ' + where, params).fetchone()[0]
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        rows = [dict(r) for r in db.execute('SELECT p.name, p.summary FROM name_profiles p WHERE ' + where +
            ' ORDER BY p.name COLLATE NOCASE LIMIT ? OFFSET ?', [*params, page_size, (page - 1) * page_size])]
        by_name = {r['name'].casefold(): r for r in rows}
        for row in rows:
            row['tags'] = []
        if rows:
            ph = ','.join('?' for _ in rows)
            for tag in db.execute(f'''SELECT pt.name, t.*, pt.notes, pt.source_id
                FROM name_profile_tags pt JOIN name_tags t ON pt.tag_id=t.id
                WHERE pt.name IN ({ph}) ORDER BY t.category, t.id''', [r['name'] for r in rows]):
                by_name[tag['name'].casefold()]['tags'].append(dict(tag))
    return {'rows': rows, 'total': total, 'page': page, 'pages': pages}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Initialize name profiles and import a local JSON catalog.')
    parser.add_argument('database', nargs='?', default=str(HERE / 'babynames.db'))
    parser.add_argument('--catalog', type=Path, default=CATALOG)
    args = parser.parse_args()
    initialize(args.database, catalog_path=args.catalog)
    print(f'Name profiles ready: {len(catalog_names(args.database))} Chinese summaries.')
