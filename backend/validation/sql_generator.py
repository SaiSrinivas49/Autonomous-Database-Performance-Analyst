import hashlib
import re


# Narrow allowlist: a single SELECT against one public table with equality predicates.
_IDENTIFIER = r'"?[A-Za-z_][A-Za-z0-9_]*"?'
_LITERAL = r"(?:'(?:''|[^'])*'|[-+]?\d+(?:\.\d+)?|TRUE|FALSE|NULL)"
_QUERY_RE = re.compile(
    rf"""
    ^\s*SELECT\s+(?P<select>\*|{_IDENTIFIER}(?:\s*,\s*{_IDENTIFIER})*)
    \s+FROM\s+(?:(?P<schema>{_IDENTIFIER})\s*\.\s*)?
    (?P<table>{_IDENTIFIER})
    \s+WHERE\s+
    (?P<predicates>{_IDENTIFIER}\s*=\s*{_LITERAL}
      (?:\s+AND\s+{_IDENTIFIER}\s*=\s*{_LITERAL})*)
    \s*;?\s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)
_PREDICATE_RE = re.compile(
    rf"(?P<column>{_IDENTIFIER})\s*=\s*{_LITERAL}",
    re.IGNORECASE,
)


def _unquote(identifier):
    identifier = identifier.strip()
    if identifier.startswith('"') and identifier.endswith('"'):
        return identifier[1:-1].replace('""', '"')
    return identifier.lower()


def parse_supported_select(sql_query):
    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("The stored SQL query is empty.")

    # Permit one optional final semicolon; reject separators/comments elsewhere.
    candidate = sql_query.strip()
    if candidate.endswith(";"):
        candidate = candidate[:-1].rstrip()
    if any(token in candidate for token in (";", "--", "/*", "*/")):
        raise ValueError("Only a single comment-free SELECT is supported.")

    match = _QUERY_RE.fullmatch(candidate)
    if not match:
        raise ValueError(
            "Unsupported query shape. Supported form: "
            "SELECT * or columns FROM [public.]table WHERE column = literal "
            "[AND column = literal]."
        )

    schema = _unquote(match.group("schema") or "public")
    table = _unquote(match.group("table"))
    if schema != "public":
        raise ValueError("Automatic index validation is restricted to the public schema.")

    predicates = [
        _unquote(item.group("column"))
        for item in _PREDICATE_RE.finditer(match.group("predicates"))
    ]
    if not predicates:
        raise ValueError("No simple equality predicate was found.")

    return {"schema": schema, "table": table, "columns": predicates}


def generate_index_statement(candidate, sql_query, inspector, dialect):
    """Generate a quoted CREATE INDEX statement using reflected table metadata."""
    if candidate.get("status") != "APPROVED_FOR_TEST":
        raise PermissionError("Only APPROVED_FOR_TEST recommendations can be validated.")
    if candidate.get("action_type") != "REVIEW_INDEX_CANDIDATE":
        raise ValueError(
            f"Action type {candidate.get('action_type')!r} is not automated in Milestone 2."
        )

    parsed = parse_supported_select(sql_query)
    relation = (candidate.get("relation") or "").strip()
    expected_relation = f"{parsed['schema']}.{parsed['table']}"
    if relation not in (parsed["table"], expected_relation):
        raise ValueError(
            f"Recommendation relation {relation!r} does not match query table "
            f"{expected_relation!r}."
        )

    available = {
        column["name"]
        for column in inspector.get_columns(parsed["table"], schema=parsed["schema"])
    }
    indexed_columns = parsed["columns"]
    if any(column not in available for column in indexed_columns):
        raise ValueError("The query references a column not present in the test table.")

    # One-column index for this first implementation. Additional predicates are
    # accepted but the leading equality column is selected deterministically.
    index_column = indexed_columns[0]
    digest = hashlib.sha1(
        f"{parsed['schema']}.{parsed['table']}|{index_column}".encode("utf-8")
    ).hexdigest()[:10]
    index_name = f"analyst_idx_{digest}"

    # SQLAlchemy 2.x Inspector has no .bind attribute; use the active Connection's dialect.
    preparer = dialect.identifier_preparer
    statement = (
        f"CREATE INDEX {preparer.quote(index_name)} "
        f"ON {preparer.quote(parsed['schema'])}.{preparer.quote(parsed['table'])} "
        f"({preparer.quote(index_column)})"
    )
    return {
        "statement": statement,
        "index_name": index_name,
        "schema": parsed["schema"],
        "table": parsed["table"],
        "column": index_column,
    }
