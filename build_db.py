"""Build babynames.db from the SSA names.zip (yobYYYY.txt: name,sex,count)."""
import argparse, sqlite3, zipfile, re, os
import profiles

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('zip_path', nargs='?', default='raw/names.zip')
parser.add_argument('db_path', nargs='?', default='babynames.db')
parser.add_argument('--preserve-profiles-from', help='Carry existing name profiles and online cache into the new database.')
args = parser.parse_args()
zip_path, db_path = args.zip_path, args.db_path
if args.preserve_profiles_from and os.path.abspath(args.preserve_profiles_from) == os.path.abspath(db_path):
    parser.error('The preserved database must be different from the output database.')
if os.path.exists(db_path):
    os.remove(db_path)
con = sqlite3.connect(db_path)
con.execute("CREATE TABLE names (year INTEGER, name TEXT, sex TEXT, count INTEGER)")
with zipfile.ZipFile(zip_path) as z:
    for fn in sorted(z.namelist()):
        m = re.fullmatch(r"yob(\d{4})\.txt", fn)
        if not m:
            continue
        year = int(m.group(1))
        rows = []
        for line in z.read(fn).decode("utf-8").splitlines():
            name, sex, cnt = line.strip().split(",")
            rows.append((year, name, sex, int(cnt)))
        con.executemany("INSERT INTO names VALUES (?,?,?,?)", rows)
con.execute("CREATE INDEX idx_name ON names(name COLLATE NOCASE, sex, year)")
con.execute("CREATE INDEX idx_year ON names(year, sex, count DESC)")
# yearly totals (births in the data per sex) for computing share
con.execute("""CREATE TABLE totals AS
               SELECT year, sex, SUM(count) AS total FROM names GROUP BY year, sex""")
con.commit()
print(con.execute("SELECT COUNT(*), MIN(year), MAX(year) FROM names").fetchone())
con.close()
profiles.initialize(db_path, previous_db=args.preserve_profiles_from)
print(f'Name profiles: {len(profiles.catalog_names(db_path))} Chinese summaries; online cache preserved when available.')
