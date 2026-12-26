"""Core queries + matplotlib charts for the baby-name explorer."""
import os, sqlite3
from matplotlib.figure import Figure

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "babynames.db")
SEX = {"F": ["F"], "M": ["M"], "B": ["F", "M"]}
LABEL = {"count": "Births", "per_million": "Per million births", "rank": "Rank (1 = most popular)"}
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
    if metric == "rank" and sex == "B":
        raise ValueError("Rank needs a single sex (female or male).")
    idx = {"count": 1, "per_million": 2, "rank": 3}[metric]
    fig = Figure(figsize=(10, 5.5))
    ax = fig.subplots()
    c, notes = con(), []
    for name in names:
        rows = [r for r in trend_rows(c, name, sex) if y0 <= r[0] <= y1]
        if not rows:
            notes.append(f"{name}: no data in this range")
            continue
        ax.plot([r[0] for r in rows], [r[idx] for r in rows], label=name, lw=2)
        pk = min(rows, key=lambda r: r[3]) if metric == "rank" else max(rows, key=lambda r: r[idx])
        notes.append(f"{name}: peak in {pk[0]} with {pk[1]:,} births" + (f" (rank {pk[3]})" if pk[3] else ""))
    if ax.lines:
        ax.legend()
    if metric == "rank":
        ax.invert_yaxis()
    ax.set(xlabel="Year", ylabel=LABEL[metric], title=f"Name trend ({SEXNAME[sex]})")
    ax.grid(alpha=.3)
    fig.tight_layout()
    return fig, notes


def top_fig(y0, y1, sex, n):
    ph = ",".join("?" * len(SEX[sex]))
    rows = con().execute(f"""SELECT name, sex, SUM(count) c FROM names
        WHERE year BETWEEN ? AND ? AND sex IN ({ph}) GROUP BY name, sex ORDER BY c DESC LIMIT ?""",
        [y0, y1, *SEX[sex], n]).fetchall()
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
