import json
import os
from typing import Any

import psycopg

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS analysis_results (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP DEFAULT now(),
    word_count INTEGER NOT NULL,
    character_count INTEGER NOT NULL,
    sentence_count INTEGER NOT NULL,
    unique_word_count INTEGER NOT NULL,
    top_words TEXT NOT NULL
)
"""

# Adds the column to tables created before sentiment existed.
ADD_SENTIMENT_SQL = """
ALTER TABLE analysis_results
    ADD COLUMN IF NOT EXISTS sentiment TEXT NOT NULL DEFAULT 'neutral'
"""

INSERT_RESULT_SQL = """
INSERT INTO analysis_results
    (word_count, character_count, sentence_count, unique_word_count, top_words,
     sentiment)
VALUES (%s, %s, %s, %s, %s, %s)
RETURNING id
"""


def get_connection() -> psycopg.Connection:
    """
    Open a new PostgreSQL connection using settings from environment variables.

    POSTGRES_HOST and POSTGRES_PORT have defaults. POSTGRES_USER,
    POSTGRES_PASSWORD, and POSTGRES_DB are required; a KeyError is raised if
    any of them is missing.
    """
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "postgres"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
    )


def init_db() -> None:
    """Create the analysis_results table if it does not already exist."""
    # Using the connection as a context manager commits on success and closes it.
    with get_connection() as conn:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(ADD_SENTIMENT_SQL)


def save_result(result: dict[str, Any]) -> int:
    """
    Insert one analysis result into analysis_results and return the new row's id.

    top_words is stored as a JSON string, e.g. '[["the", 3], ["cat", 2]]'.
    """
    with get_connection() as conn:
        row = conn.execute(
            INSERT_RESULT_SQL,
            (
                result["word_count"],
                result["character_count"],
                result["sentence_count"],
                result["unique_word_count"],
                json.dumps(result["top_words"]),
                result.get("sentiment", "neutral"),
            ),
        ).fetchone()
    return row[0]
