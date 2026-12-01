import os
import sys
import threading
import time
import urllib.request
import webbrowser
import atexit
import socket
import subprocess
from pathlib import Path

import uvicorn


def local_postgres(folder):
    import pgserver
    import psycopg
    if not (folder / "PG_VERSION").exists():
        return pgserver.get_server(folder, cleanup_mode="stop").get_uri()
    pidfile = folder / "postmaster.pid"
    if pidfile.exists():
        try:
            port = int(pidfile.read_text().splitlines()[3])
            uri = f"postgresql://postgres@127.0.0.1:{port}/postgres"
            with psycopg.connect(uri, connect_timeout=3) as db:
                if Path(db.execute("SHOW data_directory").fetchone()[0]).resolve() == folder.resolve():
                    return uri
        except (IndexError, ValueError, OSError, psycopg.Error):
            pass
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    ctl = Path(pgserver.POSTGRES_BIN_PATH) / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
    cmd = [str(ctl), "-D", str(folder)]
    subprocess.run(cmd + ["-l", str(folder.parent / "postgres-server.log"), "-o",
                          f"-h 127.0.0.1 -p {port}", "-w", "-t", "120", "start"], check=True)
    atexit.register(subprocess.run, cmd + ["-m", "fast", "-w", "stop"], check=False)
    return f"postgresql://postgres@127.0.0.1:{port}/postgres"


def ready(url):
    try:
        with urllib.request.urlopen(url + "/openapi.json", timeout=1) as response:
            import json
            return json.load(response)["info"]["title"] == "TruthLens"
    except Exception:
        return False


if __name__ == "__main__":
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
    port = int(os.getenv("TRUTHLENS_PORT", "8772"))
    url = f"http://127.0.0.1:{port}"
    show = "--no-browser" not in sys.argv
    if ready(url):
        if show:
            webbrowser.open(url)
        sys.exit(0)
    if not os.getenv("DATABASE_URL"):
        folder = Path(os.getenv("TRUTHLENS_DATA", Path(__file__).resolve().parent / "data"))
        folder.mkdir(parents=True, exist_ok=True)
        os.environ["DATABASE_URL"] = local_postgres(folder)

    def open_when_ready():
        for _ in range(120):
            if ready(url):
                webbrowser.open(url)
                return
            time.sleep(0.5)

    if show:
        threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("app:app", host="127.0.0.1", port=port)

