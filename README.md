# Baby Names Explorer

A local web page to explore US baby name popularity (1880–present) from the
[SSA baby names data](https://www.ssa.gov/OACT/babynames/index.html).
Data goes into SQLite, charts are drawn with matplotlib.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install matplotlib

mkdir raw
curl -L -o raw/names.zip https://www.ssa.gov/OACT/babynames/names.zip
.venv/bin/python build_db.py raw/names.zip babynames.db   # builds babynames.db (~120 MB)
```

## Run

```bash
.venv/bin/python app.py        # opens http://127.0.0.1:8765/
```

On macOS you can also double-click `start.command`.

## Pages

- **Name trend**: one or more names (comma separated), by sex, as births,
  per million births, or rank, over a year range.
- **Top names**: top N names for one year, or summed over a year range.

## Files

- `build_db.py`: loads `names.zip` into `babynames.db`
- `names.py`: queries and matplotlib charts
- `app.py`: local web server (stdlib `http.server`)
