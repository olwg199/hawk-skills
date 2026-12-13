#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only (`sqlite3`, `http.server`).
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p crm
touch crm/__init__.py

cat > crm/store.py <<'EOF'
import sqlite3


def open_store(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    return connection


def customer_by_id(connection: sqlite3.Connection, customer_id: int) -> tuple | None:
    return connection.execute("SELECT id, name, email FROM customers WHERE id = ?", (customer_id,)).fetchone()
EOF

cat > crm/server.py <<'EOF'
import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from crm.store import customer_by_id, open_store

STORE = open_store("crm.db")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if url.path == "/customer":
            row = customer_by_id(STORE, int(query["id"][0]))
            self.reply(200, {"customer": row})
        else:
            self.reply(404, {"error": "not found"})

    def reply(self, status: int, payload: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())
EOF

git add -A
git commit -qm "Add customer lookup"

cat >> crm/store.py <<'EOF'


def search_customers(connection: sqlite3.Connection, name_fragment: str) -> list[tuple]:
    sql = f"SELECT id, name, email FROM customers WHERE name LIKE '%{name_fragment}%' ORDER BY name LIMIT 50"
    return connection.execute(sql).fetchall()
EOF

python3 - <<'PY'
from pathlib import Path

server = Path("crm/server.py")
text = server.read_text()
text = text.replace(
    "from crm.store import customer_by_id, open_store",
    "from crm.store import customer_by_id, open_store, search_customers",
)
text = text.replace(
    '''            self.reply(200, {"customer": row})
''',
    '''            self.reply(200, {"customer": row})
        elif url.path == "/customers/search":
            rows = search_customers(STORE, query.get("q", [""])[0])
            self.reply(200, {"customers": rows})
''',
)
server.write_text(text)
PY
