
import os

import psycopg
from fastapi import FastAPI, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel

app = FastAPI(title="Notes API")


class Note(BaseModel):
    text: str


def get_connection():
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
        row_factory=dict_row,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def readiness():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1 FROM notes LIMIT 1")
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="Database is not ready",
        ) from exc

    return {"status": "ready"}


@app.get("/notes")
def get_notes():
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, text FROM notes ORDER BY id"
        ).fetchall()


@app.post("/notes", status_code=201)
def create_note(note: Note):
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO notes (text) VALUES (%s) RETURNING id, text",
            (note.text,),
        ).fetchone()
