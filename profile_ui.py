"""Server-rendered name dossiers: offline facts, SSA statistics, and online excerpts."""
from html import escape as e
from urllib.parse import urlencode

import names
import profiles

RELATION_GROUPS = [('full_names', '简称来源／可能的全称'), ('nicknames', '可用的昵称／简称'),
                   ('variants', '拼写变体与同源形式'), ('feminine', '对应的女性名'), ('masculine', '对应的男性名')]


def name_link(name, sex='B', label=None):
    url = '/?' + urlencode({'mode': 'profile', 'name': name, 'sex': sex})
    return f'<a class="name-link" href="{e(url)}">{e(label or name)}</a>'


def source_link(profile, source_id):
    source = profile['sources'][source_id]
    return f'<a class="source" href="{e(source["url"])}" target="_blank" rel="noopener noreferrer">出处 ↗</a>'


def tag_link(tag):
    url = '/?' + urlencode({'mode': 'tags', 'include': tag['id']})
    detail = tag.get('notes') or tag.get('description', '')
    return f'<a class="tag-badge tag-{e(tag["category"])}" href="{e(url)}" title="{e(detail)}">{e(tag["label"])}</a>'


def years_text(years):
    spans = []
    for year in years:
        if spans and year == spans[-1][1] + 1:
            spans[-1][1] = year
        else:
            spans.append([year, year])
    return '、'.join(str(a) if a == b else f'{a}–{b}' for a, b in spans)


def relationship_evidence(profile, entry):
    links = ' '.join(source_link(profile, source_id) for source_id in entry['source_ids'])
    notes = '；'.join(entry['notes'])
    return (f'<p class="mut small">{e(notes)}</p>' if notes else '') + f'<div class="relationship-sources">{links}</div>'


def relationship_panel(profile):
    groups = profile['relationships']
    body = '<section class="panel" id="relationships"><h2>全称、昵称与相关名字</h2><div class="relationship-grid">'
    count = 0
    for key, label in RELATION_GROUPS:
        if not groups[key]:
            continue
        count += len(groups[key])
        body += f'<article class="relationship-group"><h3>{label}</h3><ul class="relationship-list">'
        for entry in groups[key]:
            other = name_link(entry['name'])
            if key == 'full_names':
                text = f'{e(profile["name"])} 可以是 {other} 的简称／昵称。'
            elif key == 'nicknames':
                text = f'{other} 可以作为 {e(profile["name"])} 的昵称／简称。'
            elif key == 'variants':
                text = f'{other} 与 {e(profile["name"])} 有已收录的变体／同源关系。'
            else:
                text = other
            body += '<li><p>' + text + '</p>' + relationship_evidence(profile, entry) + '</li>'
        body += '</ul></article>'
    body += '</div>'
    if not count:
        body += '<p class="mut">暂未收录有出处的全称、昵称或变体关系；这不代表这个名字一定没有简称。</p>'
    body += '<p class="mut small">一个简称可以对应多个全称，也可以独立登记为正式名字。以上关系可双向查看；SSA 按实际拼写分别统计，不会把 Liam 和 William 合并。</p></section>'
    return body


def similar_panel(profile, sex):
    groups = profile['relationships']
    blocked = [r['name'] for group in groups.values() for r in group]
    spellings = names.similar_spellings(profile['name'], sex, exclude=blocked)
    body = '<section class="panel" id="similar-names"><h2>类似的名字</h2>'
    if groups['siblings']:
        body += '<h3>共享全称的其他简称／昵称</h3><ul class="relationship-list">'
        for entry in groups['siblings']:
            parents = '、'.join(name_link(n) for n in entry['via'])
            body += f'<li><p>{name_link(entry["name"])} 与 {e(profile["name"])} 都可以是 {parents} 的简称／昵称。</p>'
            body += relationship_evidence(profile, entry) + '</li>'
        body += '</ul>'
    if spellings:
        body += '<h3>拼写相近的名字</h3><div class="name-chips">' + ''.join(name_link(n, sex) for n in spellings) + '</div>'
        body += '<p class="mut small">从 SSA 累计至少有 100 次公开记录的名字中，结合开头字母、长度、拼写相似度和使用人数离线推荐，使用当前性别筛选。仅表示拼写相近，不证明同源或读音相近。</p>'
    elif not groups['siblings']:
        body += '<p class="mut">暂未找到可展示的相近名字，可以先查看上方已收录的变体或其他名字档案。</p>'
    return body + '</section>'


def online_panel(profile, sex, notice):
    cached = profile['online']
    content = cached['content'] if cached else {}
    available = bool(content.get('entries'))
    messages = {'ok': '在线资料已保存，断网后仍可查看。', 'cached': '正在使用本地缓存，未重复请求网络。',
                'not_found': '词典没有找到对应的英文人名释义，暂不补写来源或含义。',
                'error': '本次联网查询未成功，已有资料和缓存仍然保留。'}
    body = '<section class="panel" id="online"><div class="section-head"><h2>在线词源补充</h2><span class="badge">Wiktionary · 英文原文</span></div>'
    if notice in messages:
        body += f'<p class="notice" role="status">{messages[notice]}</p>'
    elif cached and cached['status'] == 'not_found':
        body += '<p class="mut">上次查询未找到英文人名释义。可以稍后重试。</p>'
    if cached and cached['status'] == 'error':
        body += f'<p class="mut">{e(cached["error"])}</p>'
    if available:
        for entry in content['entries']:
            body += '<div class="online-entry" lang="en">'
            if entry['etymology']:
                body += f'<p>{e(entry["etymology"])}</p>'
            body += '<ul>' + ''.join(f'<li>{e(d)}</li>' for d in entry['definitions']) + '</ul></div>'
        body += f'''<p class="mut small">缓存时间（UTC）：{e(cached['retrieved_at'])} ·
<a href="{e(content['source_url'])}" target="_blank" rel="noopener noreferrer">原始词条 ↗</a> ·
<a href="{e(content['revision_url'])}" target="_blank" rel="noopener noreferrer">所存版本 ↗</a><br>
来源：Wiktionary contributors · <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>。
社区词典原文摘录，未人工核对或自动翻译，不会覆盖本地中文说明。</p>'''
    else:
        body += '<p class="mut">点击后查询英文维基词典的人名词源和释义，并缓存到本机；没有收录的名字不会自动生成解释。</p>'
    label = '刷新在线资料' if available else '联网补充资料'
    body += f'''<form method="post" action="/lookup" data-online>
<input type="hidden" name="name" value="{e(profile['name'])}">
<input type="hidden" name="sex" value="{e(sex)}">
<input type="hidden" name="force" value="{1 if cached else 0}">
<button type="submit">{label}</button> <span class="mut small">仅在点击时联网；只发送当前名字，无需 API Key。</span>
</form></section>'''
    return body


def render(a, png):
    get = lambda key, default: a.get(key, [default])[0]
    name, sex = get('name', 'Liam'), get('sex', 'M')
    metric = get('metric', 'percent')
    if metric == 'per_million':
        metric = 'percent'
    options = [('B', '男+女'), ('F', '女'), ('M', '男')]
    select = lambda current, values: ''.join(f'<option value="{key}"{" selected" if key == current else ""}>{label}</option>' for key, label in values)
    catalog = profiles.catalog_names(names.DB)
    form = f'''<form class="profile-search" action="/">
<input type="hidden" name="mode" value="profile">
<label>名字 <input name="name" value="{e(name)}" list="profile-names" maxlength="64" required placeholder="例如 Liam、Athena、Charlie"></label>
<datalist id="profile-names">{''.join(f'<option value="{e(n)}">' for n in catalog)}</datalist>
<label>热度统计 <select name="sex">{select(sex, options)}</select></label>
<label>趋势指标 <select name="metric">{select(metric, [('percent', '出生占比（%）'), ('count', '出生人数')])}</select></label>
<button>查看名字档案</button></form>
<p class="mut small">已有 {len(catalog)} 个名字的中文说明；其他名字也可查看 SSA 热度，并尝试联网补充词源。</p>'''
    try:
        if sex not in names.SEX or metric not in ('percent', 'count'):
            raise ValueError('请选择有效的性别和趋势指标。')
        profile = profiles.get_profile(names.DB, name)
        stats = names.popularity_summary(profile['name'], sex)
    except ValueError as exc:
        return form, f'<p class="err" role="alert">{e(str(exc))}</p>'

    body = f'<section class="panel profile-intro"><p class="eyebrow">名字档案 · NAME PROFILE</p><h2 class="profile-name">{e(profile["name"])}</h2>'
    if profile['summary']:
        body += f'<p class="summary">{e(profile["summary"])}</p><span class="badge">本地中文说明 · 可离线查看</span>'
    else:
        body += '<p class="mut">这个名字的中文背景资料尚未收录。下方仍可查看历史热度，或点击“联网补充资料”查询词源。</p>'
    full_names = profile['relationships']['full_names']
    nicknames = profile['relationships']['nicknames']
    if full_names:
        links = '、'.join(name_link(r['name']) for r in full_names)
        body += f'<p class="relationship-summary"><strong>{e(profile["name"])}</strong> 可以是 {links} 的简称／昵称。</p>'
    elif nicknames:
        links = '、'.join(name_link(r['name']) for r in nicknames)
        body += f'<p class="relationship-summary">已收录的昵称／简称：{links}。</p>'
    if profile['tags']:
        body += '<div class="tag-badges" aria-label="名字标签">' + ''.join(tag_link(t) for t in profile['tags']) + '</div>'
        body += '<details class="tag-evidence"><summary>标签依据</summary><ul>'
        for tag in profile['tags']:
            body += f'<li><strong>{e(tag["label"])}</strong>：{e(tag["notes"] or tag["description"])} {source_link(profile, tag["source_id"])}</li>'
        body += '</ul></details>'
    else:
        body += '<p class="mut small">标签尚未整理；未标注不代表没有某种背景。<a href="/?mode=tags">按标签选名字 ↗</a></p>'
    body += '</section>'

    if profile['origins']:
        body += '<section class="panel"><h2>来源与含义</h2><div class="origin-grid">'
        for origin in profile['origins']:
            uncertain = '<span class="badge uncertain">词源尚有争议</span>' if origin['certainty'] == 'uncertain' else ''
            body += f'''<article class="origin"><h3>{e(origin['language'])} {uncertain}</h3>
<p class="meaning">{e(origin['meaning'])}</p><p class="mut">词根／演化：{e(origin['root'])}</p>
<p>{e(origin['notes'])} {source_link(profile, origin['source_id'])}</p></article>'''
        body += '</div></section>'

    body += relationship_panel(profile)
    body += similar_panel(profile, sex)

    if profile['stories']:
        body += '<section class="panel"><h2>历史与文化典故</h2>'
        for story in profile['stories']:
            body += f'<article><h3>{e(story["title"])}</h3><p>{e(story["body"])} {source_link(profile, story["source_id"])}</p></article>'
        body += '</section>'

    body += '<section class="panel"><div class="section-head"><h2>历史上什么时候最火？</h2><span class="badge">美国 SSA · ' + dict(options)[sex] + '</span></div>'
    if stats:
        count, share, rank = stats['count_peak'], stats['share_peak'], stats['best_rank']
        body += f'''<div class="stats-grid">
<article class="stat"><div class="mut">出生人数最多</div><strong>{count['value']:,}<small> 人</small></strong><div>{years_text(count['years'])}</div></article>
<article class="stat"><div class="mut">出生占比最高</div><strong>{names.percentage_label(share['value'])}</strong><div>{years_text(share['years'])}</div></article>'''
        if rank:
            body += f'<article class="stat"><div class="mut">历史最佳排名</div><strong>#{rank["value"]}</strong><div>{years_text(rank["years"])}</div></article>'
        else:
            body += '<article class="stat"><div class="mut">历史最佳排名</div><strong class="stat-text">请选择单一性别</strong><div>男＋女不混合计算排名</div></article>'
        body += f'</div><p>SSA 首次公开记录：<strong>{stats["first_recorded"]}</strong> 年；累计记录 <strong>{stats["total_births"]:,}</strong> 人。</p>'
        if stats['latest']:
            latest = stats['latest']
            body += f'<p>{stats["dataset_to"]} 年：{latest[1]:,} 人，出生占比 {names.percentage_label(latest[2])}' + (f'，排名 #{latest[3]}' if latest[3] else '') + '。</p>'
        else:
            body += f'<p>{stats["dataset_to"]} 年没有公开记录；最近一次公开记录在 {stats["last_recorded"]} 年。</p>'
        fig, _ = names.trend_fig([profile['name']], sex, metric, stats['dataset_from'], stats['dataset_to'])
        body += png(fig)
    else:
        body += '<p class="mut">SSA 数据中没有找到这个名字在所选性别下的公开记录。可以换一个性别查看。</p>'
    body += '<p class="mut small">“人数最多”和“占比最高”可能发生在不同年份；并列年份全部列出。占比以已公布的同一性别 SSA 记录为分母，排名按更高人数的名字数＋1 计算。SSA 数据从 1880 年开始，少于 5 次的记录不公开，因此“首次记录”不是名字的诞生时间，未出现也不代表实际人数为零。</p></section>'

    body += online_panel(profile, sex, get('lookup', ''))
    if profile['sources']:
        body += '<section class="panel"><h2>中文说明的资料出处</h2><ul class="sources">'
        for source in profile['sources'].values():
            body += f'<li><a href="{e(source["url"])}" target="_blank" rel="noopener noreferrer">{e(source["title"])}</a><span class="mut small"> · 核对日期 {e(source["accessed_on"])}</span></li>'
        body += '</ul></section>'
    body += '<details class="panel"><summary>浏览已收录的中文名字档案</summary><div class="name-chips">' + ''.join(name_link(n) for n in catalog) + '</div></details>'
    body += '''<script>document.querySelectorAll('form[data-online]').forEach(form => form.addEventListener('submit', () => { const button = form.querySelector('button'); button.disabled = true; button.textContent = '正在查询并保存…'; }));</script>'''
    return form, body
