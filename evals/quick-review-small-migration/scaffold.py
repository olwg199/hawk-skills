def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only (`sqlite3`).
- Migrations in `migrations/` run in file-name order and are never edited after they ship. SQLite cannot rename a
  column in place on our minimum version, so a rename rebuilds the table and must copy every existing column.
""")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("migrations/001_users.sql", r"""CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
""")
    repo.write("migrations/002_marketing_consent.sql", r"""ALTER TABLE users ADD COLUMN marketing_opt_in INTEGER NOT NULL DEFAULT 0;
""")
    repo.write("users/repository.py", r"""import sqlite3


def find_by_email(connection: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT user_id, email, display_name, marketing_opt_in FROM users WHERE email = ?", (email,)
    ).fetchone()


def newsletter_recipients(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute("SELECT email FROM users WHERE marketing_opt_in = 1 ORDER BY user_id")
    return [row["email"] for row in rows]
""")
    repo.commit("Users with marketing consent")

    repo.write("migrations/003_rename_email.sql", r"""CREATE TABLE users_new (
    user_id INTEGER PRIMARY KEY,
    email_address TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    marketing_opt_in INTEGER NOT NULL DEFAULT 0
);

INSERT INTO users_new (user_id, email_address, display_name)
SELECT user_id, email, display_name FROM users;

DROP TABLE users;
ALTER TABLE users_new RENAME TO users;
""")
    repo.write("users/repository.py", r"""import sqlite3


def find_by_email(connection: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT user_id, email_address, display_name, marketing_opt_in FROM users WHERE email_address = ?", (email,)
    ).fetchone()


def newsletter_recipients(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute("SELECT email_address FROM users WHERE marketing_opt_in = 1 ORDER BY user_id")
    return [row["email_address"] for row in rows]
""")
