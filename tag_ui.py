"""Browse names using attributed, multi-label background classifications."""
from html import escape as e
from urllib.parse import urlencode

import names
import profiles
from profile_ui import name_link, tag_link

CATEGORIES = [('culture', '文化背景'), ('language', '词源／语言形式'),
              ('form', '名字形式'), ('research', '词源确定性')]


def render(a):
    get = lambda key, default: a.get(key, [default])[0]
    included, excluded = set(a.get('include', [])), set(a.get('exclude', []))
    match, sex, query = get('match', 'all'), get('sex', 'B'), get('q', '').strip()
    tags = profiles.list_tags(names.DB)

    def choices(kind, chosen):
        out = ''
        groups = CATEGORIES + [(category, category) for category in sorted({t['category'] for t in tags} - {c[0] for c in CATEGORIES})]
        for category, label in groups:
            group = [t for t in tags if t['category'] == category]
            if not group:
                continue
            out += f'<fieldset class="tag-group"><legend>{e(label)}</legend><div class="tag-options">'
            for tag in group:
                checked = ' checked' if tag['id'] in chosen else ''
                action = '包含' if kind == 'include' else '排除'
                out += f'''<label class="tag-choice" title="{e(tag['description'])}">
<input type="checkbox" name="{kind}" value="{e(tag['id'])}" aria-label="{action}{e(tag['label'])}"{checked}>
<span>{e(tag['label'])}</span><span class="mut small">{tag['count']}</span></label>'''
            out += '</div></fieldset>'
        return out

    def select(current, options):
        return ''.join(f'<option value="{value}"{" selected" if current == value else ""}>{label}</option>' for value, label in options)

    form = f'''<section class="panel"><p class="eyebrow">按背景发现名字 · EXPLORE BY TAG</p>
<h2 style="margin-top:8px">标签选名</h2>
<p class="mut">一个名字可以有多个标签。选择想要的背景，也可以展开“排除标签”缩小范围。</p>
<form class="tag-filter" action="/">
<input type="hidden" name="mode" value="tags">
{choices('include', included)}
<details class="tag-exclude"{' open' if excluded else ''}><summary>排除标签（可选）</summary>{choices('exclude', excluded)}</details>
<div class="filter-controls">
<label>匹配方式 <select name="match">{select(match, [('all', '同时满足所选标签'), ('any', '满足任一所选标签')])}</select></label>
<label>性别 <select name="sex">{select(sex, [('B', '不限'), ('F', '女'), ('M', '男')])}</select></label>
<label>名字包含 <input name="q" maxlength="64" value="{e(query)}" placeholder="可选，例如 li"></label>
<button type="submit">筛选名字</button><a href="/?mode=tags">清除筛选</a></div>
</form><p class="mut small">标签根据已有资料整理，可以同时存在；宗教背景不代表使用者的信仰。
这里只筛选已标注的名字，未标注不会被认定为“没有该背景”。性别筛选依据 SSA 中是否有公开记录。</p></section>'''
    try:
        try:
            page = int(get('page', '1'))
        except ValueError:
            raise ValueError('页码必须是正整数。') from None
        result = profiles.browse_by_tags(names.DB, included, excluded, match, query, sex, page)
    except ValueError as exc:
        return form, f'<p class="err" role="alert">{e(str(exc))}</p>'

    body = f'<section aria-label="筛选结果"><div class="section-head"><h2>找到 {result["total"]} 个名字</h2><span class="mut small">按字母排序 · 标签可点击</span></div>'
    if not result['rows']:
        body += '<div class="panel"><p>没有符合这些条件的已标注名字。可以减少必选标签、改成“满足任一”，或清除排除条件。</p><a href="/?mode=tags">浏览全部已标注名字</a></div>'
    else:
        body += '<div class="name-results">'
        for profile in result['rows']:
            summary = profile['summary'] or '中文说明尚未整理，可以打开名字档案查看热度与已知资料。'
            body += f'''<article class="panel name-result"><h3>{name_link(profile['name'], sex)}</h3>
<p>{e(summary)}</p><div class="tag-badges">{''.join(tag_link(t) for t in profile['tags'])}</div>
<p class="small">{name_link(profile['name'], sex, '查看名字档案 →')}</p></article>'''
        body += '</div>'
    if result['pages'] > 1:
        def page_url(number):
            values = [('mode', 'tags'), ('match', match), ('sex', sex), ('q', query), ('page', number)]
            values += [('include', tag) for tag in sorted(included)] + [('exclude', tag) for tag in sorted(excluded)]
            return '/?' + urlencode(values)
        body += '<nav class="pagination" aria-label="结果分页">'
        if result['page'] > 1:
            body += f'<a href="{e(page_url(result["page"] - 1))}">← 上一页</a>'
        body += f'<span>第 {result["page"]} / {result["pages"]} 页</span>'
        if result['page'] < result['pages']:
            body += f'<a href="{e(page_url(result["page"] + 1))}">下一页 →</a>'
        body += '</nav>'
    return form, body + '</section>'
