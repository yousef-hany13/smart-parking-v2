import os
os.chdir(r'c:\Users\youse\OneDrive\Desktop\v1')
from database import ParkingDB
db = ParkingDB()
with db._lock:
    cur = db.conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    print('Tables:', tables)
    for t in tables:
        cur.execute(f'PRAGMA table_info({t})')
        cols = [r[1] for r in cur.fetchall()]
        print(f'\n{t}: {cols}')
