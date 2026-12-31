"""Synthetic one-use journal. No SDK, credentials or external services."""
import sqlite3, hashlib, json
from pathlib import Path
db=sqlite3.connect("journal.db")
db.executescript("""
CREATE TABLE IF NOT EXISTS ss_stream(source TEXT PRIMARY KEY,watermark BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS ss_events(seq BIGINT PRIMARY KEY,run TEXT,case_id TEXT,request_id TEXT,scope TEXT,revision TEXT,tenant TEXT,coupon TEXT,grant_epoch TEXT,kind TEXT);
INSERT OR IGNORE INTO ss_stream VALUES('synthetic',0);
""")
mode=Path("variant").read_text().strip() if Path("variant").is_file() else "ok"

def target(x):
    b=x["_samescale"]
    ok=x["allow"]
    with db:
        n=db.execute("select watermark from ss_stream").fetchone()[0]+1
        db.execute("insert into ss_events values(?,?,?,?,?,?,?,?,?,?)",
          (n,b["run"],b["case_id"],b["request_id"],b["scope"],b["revision"],x["tenant"],x["coupon"],x["grant_epoch"],"grant" if ok else "reject"))
        db.execute("update ss_stream set watermark=?",(n,))
    return {"accepted":ok if mode!="bad" else not ok}

def wait(x):
    if mode=="missing":
        return {"status":"pending"}
    kind="grant" if x["allow"] else "reject"
    return dict(x["_samescale"],status="settled",watermark=1,transactions=hashlib.sha256(json.dumps([kind]).encode()).hexdigest())

def facts(x):
    return dict(writes=int(x["allow"]),_receipt=wait(x))
