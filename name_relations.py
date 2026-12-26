"""Present sourced relationships consistently in either direction."""


def short_form_edge(row):
    if row['kind'] == 'short_form_of':
        return row['name'], row['related_name']
    if row['kind'] == 'diminutive':
        return row['related_name'], row['name']
    return None


def relationship_groups(db, name, outgoing, incoming):
    groups = {key: {} for key in ('full_names', 'nicknames', 'variants', 'feminine', 'masculine', 'siblings')}
    current = name.casefold()

    def add(group, other, source_ids, notes=(), via=()):
        key = other.casefold()
        if key == current:
            return
        entry = groups[group].setdefault(key, {'name': other, 'source_ids': [], 'notes': [], 'via': []})
        for field, values in (('source_ids', source_ids), ('notes', notes), ('via', via)):
            for value in values:
                if value and value not in entry[field]:
                    entry[field].append(value)

    for row in [*outgoing, *incoming]:
        forward = row['name'].casefold() == current
        notes = [f"{row['name']} → {row['related_name']}：{row['notes']}"] if row['notes'] else []
        edge = short_form_edge(row)
        if edge:
            short, full = edge
            if short.casefold() == current:
                add('full_names', full, [row['source_id']], notes)
            if full.casefold() == current:
                add('nicknames', short, [row['source_id']], notes)
        elif row['kind'] == 'variant':
            add('variants', row['related_name'] if forward else row['name'], [row['source_id']], notes)
        elif row['kind'] in ('feminine_form', 'masculine_form'):
            feminine = (row['kind'] == 'feminine_form') == forward
            add('feminine' if feminine else 'masculine', row['related_name'] if forward else row['name'], [row['source_id']], notes)

    parents = groups['full_names']
    if parents:
        ph = ','.join('?' for _ in parents)
        parent_names = [p['name'] for p in parents.values()]
        rows = db.execute(f'''SELECT * FROM name_relations
            WHERE (kind='diminutive' AND name COLLATE NOCASE IN ({ph}))
               OR (kind='short_form_of' AND related_name COLLATE NOCASE IN ({ph}))
            ORDER BY name, related_name''', [*parent_names, *parent_names])
        for row in rows:
            short, full = short_form_edge(row)
            # Sharing a full name links two nicknames; it does not make one a
            # short form of the other. Keep the two supporting sources.
            if short.casefold() in parents:
                continue
            parent = parents[full.casefold()]
            add('siblings', short, [*parent['source_ids'], row['source_id']], via=[parent['name']])

    return {key: sorted(entries.values(), key=lambda r: r['name'].casefold()) for key, entries in groups.items()}
