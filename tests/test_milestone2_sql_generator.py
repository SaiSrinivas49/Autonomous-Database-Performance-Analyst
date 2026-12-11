import pytest
from sqlalchemy.dialects import postgresql

from backend.validation.sql_generator import (
    generate_index_statement,
    parse_supported_select,
)


class FakeInspector:
    def get_columns(self, table, schema=None):
        assert table == "film"
        assert schema == "public"
        return [
            {"name": "film_id"},
            {"name": "rental_duration"},
            {"name": "rating"},
        ]


def test_parses_supported_pagila_query():
    assert parse_supported_select(
        "SELECT * FROM film WHERE rental_duration = 7;"
    ) == {
        "schema": "public",
        "table": "film",
        "columns": ["rental_duration"],
    }


def test_parses_multiple_equality_predicates():
    parsed = parse_supported_select(
        "SELECT title, rating FROM public.film "
        "WHERE rental_duration = 7 AND rating = 'PG-13'"
    )
    assert parsed["columns"] == ["rental_duration", "rating"]


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM film",
        "SELECT * FROM film JOIN language ON film.language_id = language.language_id "
        "WHERE film.rental_duration = 7",
        "SELECT * FROM film WHERE rental_duration = 7; DROP TABLE film",
        "WITH x AS (SELECT * FROM film) SELECT * FROM x",
        "SELECT pg_sleep(10) FROM film WHERE rental_duration = 7",
        "SELECT * FROM analyst.recommendations WHERE status = 'PENDING_REVIEW'",
        "SELECT * FROM film WHERE rental_duration = 7 -- comment",
    ],
)
def test_rejects_unsupported_or_unsafe_query_shapes(query):
    with pytest.raises(ValueError):
        parse_supported_select(query)


def test_requires_human_approval():
    candidate = {
        "status": "PENDING_REVIEW",
        "action_type": "REVIEW_INDEX_CANDIDATE",
        "relation": "public.film",
    }
    with pytest.raises(PermissionError):
        generate_index_statement(
            candidate,
            "SELECT * FROM film WHERE rental_duration = 7",
            FakeInspector(),
            postgresql.dialect(),
        )


def test_generates_deterministic_quoted_index_sql():
    candidate = {
        "status": "APPROVED_FOR_TEST",
        "action_type": "REVIEW_INDEX_CANDIDATE",
        "relation": "public.film",
    }
    generated = generate_index_statement(
        candidate,
        "SELECT * FROM film WHERE rental_duration = 7",
        FakeInspector(),
        postgresql.dialect(),
    )
    assert generated["table"] == "film"
    assert generated["column"] == "rental_duration"
    assert generated["statement"].startswith("CREATE INDEX ")
    assert "public.film" in generated["statement"]
    assert "rental_duration" in generated["statement"]
