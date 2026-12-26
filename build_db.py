"""Build babynames.db from the SSA names.zip (yobYYYY.txt: name,sex,count)."""
import sqlite3, sys, zipfile, re, os

zip_path = sys.argv[1] if len(sys.argv) > 1 else "raw/names.zip"
db_path = sys.argv[2] if len(sys.argv) > 2 else "babynames.db"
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
