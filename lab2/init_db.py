import os
import psycopg

DATABASE_URL = os.environ["DATABASE_URL"]
JUPYTERHUB_DB = os.environ["JUPYTERHUB_DB"]

with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
    exists = conn.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s", (JUPYTERHUB_DB,)
    ).fetchone()

    if exists:
        print(f"База {JUPYTERHUB_DB} уже существует")
    else:
        conn.execute(f'CREATE DATABASE "{JUPYTERHUB_DB}"')
        print(f"База {JUPYTERHUB_DB} создана")
