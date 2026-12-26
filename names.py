"""Core queries + matplotlib charts for the baby-name explorer."""
import os, sqlite3
from contextlib import closing
from difflib import SequenceMatcher
from math import log1p
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "babynames.db")
SEX = {"F": ["F"], "M": ["M"], "B": ["F", "M"]}
LABEL = {"count": "Births", "percent": "Share of births (%)", "rank": "Rank (1 = most popular)"}
SEXNAME = {"F": "female", "M": "male", "B": "all"}


def con():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def year_range():
    return con().execute("SELECT MIN(year), MAX(year) FROM names").fetchone()


def trend_rows(c, name, sex):
    ph = ",".join("?" * len(SEX[sex]))
    rows = c.execute(f"""SELECT year, SUM(count) FROM names
        WHERE name=? COLLATE NOCASE AND sex IN ({ph}) GROUP BY year ORDER BY year""",
        [name, *SEX[sex]]).fetchall()
    tot = dict(c.execute(f"SELECT year, SUM(total) FROM totals WHERE sex IN ({ph}) GROUP BY year", SEX[sex]))
    out = []
    for y, n in rows:
        rank = c.execute("SELECT 1+COUNT(*) FROM names WHERE year=? AND sex=? AND count>?",
                         (y, sex, n)).fetchone()[0] if sex != "B" else None
        out.append((y, n, n * 1e6 / tot[y], rank))
    return out


def trend_fig(names, sex, metric, y0, y1):
    """Returns (Figure, notes[list of str]). Raises ValueError on bad input."""
    if metric == 'per_million':  # Keep saved links/callers working with percentage display.
        metric = 'percent'
    if metric == "rank" and sex == "B":
        raise ValueError("Rank needs a single sex (female or male).")
    idx = {"count": 1, "percent": 2, "rank": 3}[metric]
    fig = Figure(figsize=(10, 5.5))
    ax = fig.subplots()
    c, notes = con(), []
    for name in names:
        rows = [r for r in trend_rows(c, name, sex) if y0 <= r[0] <= y1]
        if not rows:
            notes.append(f"{name}: no data in this range")
            continue
        values = [r[idx] / 10000 if metric == 'percent' else r[idx] for r in rows]
        ax.plot([r[0] for r in rows], values, label=name, lw=2)
        pk = min(rows, key=lambda r: r[3]) if metric == "rank" else max(rows, key=lambda r: r[idx])
        notes.append(f"{name}: peak in {pk[0]} with {pk[1]:,} births" + (f" (rank {pk[3]})" if pk[3] else ""))
    if ax.lines:
        ax.legend()
    if metric == "rank":
        ax.invert_yaxis()
    if metric == 'percent':
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100))
    ax.set(xlabel="Year", ylabel=LABEL[metric], title=f"Name trend ({SEXNAME[sex]})")
    ax.grid(alpha=.3)
    fig.tight_layout()
    return fig, notes


def percentage_label(per_million):
    """Display existing share values as percentages, with precision for rare names."""
    percent = per_million / 10000
    return f'{percent:.4f}%' if 0 < percent < .01 else f'{percent:.2f}%'


def top_rows(y0, y1, sex, n):
    ph = ",".join("?" * len(SEX[sex]))
    with closing(con()) as c:
        return c.execute(f"""SELECT name, sex, SUM(count) c FROM names
            WHERE year BETWEEN ? AND ? AND sex IN ({ph}) GROUP BY name, sex
            ORDER BY c DESC, name, sex LIMIT ?""", [y0, y1, *SEX[sex], n]).fetchall()


def top_fig(y0, y1, sex, n):
    rows = top_rows(y0, y1, sex, n)
    fig = Figure(figsize=(9, 0.32 * max(len(rows), 1) + 1.5))
    ax = fig.subplots()
    ax.barh([f"{i+1}. {r[0]}" for i, r in enumerate(rows)], [r[2] for r in rows],
            color=["#db2777" if r[1] == "F" else "#2563eb" for r in rows])
    ax.invert_yaxis()
    for i, r in enumerate(rows):
        ax.text(r[2], i, f" {r[2]:,}", va="center", fontsize=8)
    span = str(y0) if y0 == y1 else f"{y0}-{y1}"
    ax.set(xlabel="Births", title=f"Top {n} names, {span} ({SEXNAME[sex]})")
    ax.margins(x=.12)
    fig.tight_layout()
    return fig, []


def popularity_summary(name, sex):
    """Compute observed US popularity; never conflate birth-count and share peaks."""
    if sex not in SEX:
        raise ValueError('bad sex parameter')
    with closing(con()) as c:
        rows = trend_rows(c, name, sex)
        first_year, latest_year = c.execute('SELECT MIN(year), MAX(year) FROM names').fetchone()
    if not rows:
        return None

    def peak(index, smallest=False):
        value = (min if smallest else max)(r[index] for r in rows)
        return {'value': value, 'years': [r[0] for r in rows if r[index] == value]}

    latest = next((r for r in rows if r[0] == latest_year), None)
    return {'first_recorded': rows[0][0], 'last_recorded': rows[-1][0],
            'dataset_from': first_year, 'dataset_to': latest_year,
            'total_births': sum(r[1] for r in rows), 'latest': latest,
            'count_peak': peak(1), 'share_peak': peak(2),
            'best_rank': peak(3, smallest=True) if sex != 'B' else None}


def similar_spellings(name, sex='B', exclude=(), limit=6):
    """Bounded, offline spelling suggestions from SSA, not claims of shared origin."""
    if sex not in SEX:
        raise ValueError('bad sex parameter')
    folded = name.casefold()
    if len(folded) < 2 or not 1 <= limit <= 12:
        return []
    blocked = {folded, *(n.casefold() for n in exclude)}
    prefix = name[:2].replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    ph = ','.join('?' for _ in SEX[sex])
    with closing(con()) as c:
        rows = c.execute(f'''SELECT name, SUM(count) AS births FROM names
            WHERE name LIKE ? ESCAPE '\\' AND sex IN ({ph}) AND LENGTH(name) BETWEEN ? AND ?
            GROUP BY name COLLATE NOCASE HAVING SUM(count)>=100
            ORDER BY births DESC, name LIMIT 200''',
            [prefix, *SEX[sex], max(2, len(name) - 2), len(name) + 2]).fetchall()
    candidates = []
    for other, births in rows:
        if other.casefold() in blocked:
            continue
        score = SequenceMatcher(None, folded, other.casefold(), autojunk=False).ratio()
        if score >= .7:
            candidates.append((score, births, other))
    candidates.sort(key=lambda r: (-r[0] * log1p(r[1]), -r[0], -r[1], r[2].casefold()))
    return [r[2] for r in candidates[:limit]]
