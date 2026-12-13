import json

from app.rag.query_decomposer import (
    DecomposedQuery,
    QueryDecomposer,
)


def test_parse_single_query() -> None:

    response = json.dumps(
        {
            "queries": [
                "What is the refund period?"
            ]
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert queries == [
        DecomposedQuery(
            query="What is the refund period?"
        )
    ]


def test_parse_multiple_queries() -> None:

    response = json.dumps(
        {
            "queries": [
                "What is the P1 support response target?",
                "What is the domestic meal allowance?",
            ]
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert len(queries) == 2

    assert (
        queries[0].query
        == "What is the P1 support response target?"
    )

    assert (
        queries[1].query
        == "What is the domestic meal allowance?"
    )


def test_parse_markdown_json() -> None:

    response = (
        "```json\n"
        "{\n"
        '  "queries": [\n'
        '    "What is the P1 support response target?",\n'
        '    "What is the domestic meal allowance?"\n'
        "  ]\n"
        "}\n"
        "```"
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert len(queries) == 2

    assert (
        queries[0].query
        == "What is the P1 support response target?"
    )

    assert (
        queries[1].query
        == "What is the domestic meal allowance?"
    )


def test_duplicate_queries_are_removed() -> None:

    response = json.dumps(
        {
            "queries": [
                "What is the refund period?",
                "What is the refund period?",
            ]
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert len(queries) == 1


def test_empty_query_is_ignored() -> None:

    response = json.dumps(
        {
            "queries": [
                "",
                "What is the refund period?",
                "   ",
            ]
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert len(queries) == 1

    assert (
        queries[0].query
        == "What is the refund period?"
    )


def test_invalid_json_returns_empty_list() -> None:

    response = "This is not JSON."

    queries = QueryDecomposer._parse_response(
        response
    )

    assert queries == []


def test_invalid_structure_returns_empty_list() -> None:

    response = json.dumps(
        {
            "query": "What is the refund period?"
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert queries == []


def test_non_string_queries_are_ignored() -> None:

    response = json.dumps(
        {
            "queries": [
                "What is the refund period?",
                123,
                None,
            ]
        }
    )

    queries = QueryDecomposer._parse_response(
        response
    )

    assert len(queries) == 1

    assert (
        queries[0].query
        == "What is the refund period?"
    )


def test_maximum_query_limit_in_decompose() -> None:

    class FakeLLM:

        async def generate(
            self,
            prompt: str,
        ) -> str:

            return json.dumps(
                {
                    "queries": [
                        "Question 1",
                        "Question 2",
                        "Question 3",
                        "Question 4",
                        "Question 5",
                        "Question 6",
                        "Question 7",
                    ]
                }
            )

    decomposer = QueryDecomposer(
        llm=FakeLLM()
    )

    import asyncio

    queries = asyncio.run(
        decomposer.decompose(
            "Give me several pieces of information."
        )
    )

    assert len(queries) == 5