"""Insert the fictional fixtures for an existing administrator in PostgreSQL."""
import argparse
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--username", default="Raj07s")
username = parser.parse_args().username.strip().lower()
samples = json.loads((root/"fixtures/demo-assessments.json").read_text())
if os.getenv("DATABASE_URL"):
    connection = psycopg.connect(os.environ["DATABASE_URL"])
else:
    port = (root/"data/postmaster.pid").read_text().splitlines()[3]
    connection = psycopg.connect(host="127.0.0.1", port=port, user="postgres", dbname="postgres")
with connection as db:
    owner = db.execute("SELECT a.id FROM accounts a JOIN administrators m ON m.account_id=a.id WHERE a.username=%s", (username,)).fetchone()
    if not owner:
        raise SystemExit("An existing administrator account is required.")
    db.execute("INSERT INTO workspaces VALUES (%s) ON CONFLICT DO NOTHING",(owner[0],))
    ids=[]
    for i,sample in enumerate(samples):
        kind, title, risk = sample["kind"], sample["title"], sample["risk"]
        ident=str(uuid.uuid5(uuid.UUID(owner[0]),f"truthlens-example-v1-{i}"))
        ids.append(ident)
        created=(datetime.now(timezone.utc)-timedelta(minutes=15*i)).isoformat()
        confidence=max(risk,100-risk)
        verdict="Uncertain" if confidence<70 else ("Likely genuine" if risk<50 else ("Likely fake" if kind=="news" else "Likely manipulated"))
        report=dict(id=ident,kind=kind,title="[Demo] "+title,created=created,risk=risk,confidence=confidence,verdict=verdict,isDemo=True,details=["Fictional example for exploring the interface. The scores and assessment are illustrative."])
        db.execute("INSERT INTO reports(id,workspace,created,report) VALUES(%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING",(ident,owner[0],created,json.dumps(report)))
    count=db.execute("SELECT COUNT(*) FROM reports WHERE workspace=%s AND id=ANY(%s)",(owner[0],ids)).fetchone()[0]
    assert count==12
    print("Verified 12 demo assessments: 6 news and 6 image.")
