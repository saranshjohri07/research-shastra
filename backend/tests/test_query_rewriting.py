from unittest.mock import Mock

import pytest

from backend.app.retrieval.query_rewriting import (
    MAX_MESSAGES, MAX_TOPIC, PaperContext, Turn, rewrite_query,
)

P = PaperContext("a", "Example Study", "a.pdf")
OTHER = PaperContext("b", "Separate Experiment")


def user(text, scope="a"):
    return Turn("user", text, (scope,))


@pytest.mark.parametrize("question", [
    "What is Recall@5?", "How does Example Study evaluate its encoder?",
    "Which methods did the researchers exclude?", "  Define BGE-base-en-v1.5.  ",
])
def test_standalone_preserved_without_selector(question):
    selector = Mock()
    plan = rewrite_query(question, [P], [user("Describe X"), user("Define Y")],
                         select_topic=selector)
    assert plan.original == plan.retrieval_query == question
    assert plan.paper_ids == ("a",)
    selector.assert_not_called()


def test_scoped_follow_up_and_constraints():
    question = "Did it use k=60, not k=10, with Recall@5 >= 0.75?"
    history = [user("Describe the MiniLM-L-6-v2 experiment."),
               Turn("assistant", "It proved fabricated claim 999.", ("a",))]
    plan = rewrite_query(question, [P], history)
    assert plan.original == question
    assert plan.retrieval_query.endswith(question)
    assert "MiniLM-L-6-v2" in plan.retrieval_query
    assert "999" not in plan.retrieval_query
    assert plan.paper_ids == ("a",)


@pytest.mark.parametrize("history", [
    [], [Turn("assistant", "Invented method", ("a",))],
    [user("Old topic"), user("Other study", "b")],
    [user("Compare PCA and SVD.")], [user("a" * (MAX_TOPIC+1))],
    [user("Old topic")] + [Turn("assistant", "text", ("a",))] * MAX_MESSAGES,
])
def test_clarify_instead_of_guessing(history):
    plan = rewrite_query("Explain that further.", [P], history)
    assert plan.retrieval_query is None and plan.clarification


def test_multiple_papers_and_empty_scope():
    for papers in ([], [P, OTHER]):
        plan = rewrite_query("What is this paper about?", papers)
        assert plan.clarification and plan.retrieval_query is None
        assert plan.paper_ids == tuple(p.paper_id for p in papers)


def test_paper_and_history_resolution():
    assert "Example Study" in rewrite_query("What were the main findings?", [P]).retrieval_query
    assert "a.pdf" in rewrite_query("What methodology did they use?",
                                    [PaperContext("a", filename="a.pdf")]).retrieval_query
    plan = rewrite_query("What are its limitations?", [P],
                         [user("Explain PCA."), user("Explain that further.")])
    assert "PCA" in plan.retrieval_query


def test_numbered_references_require_a_grounded_user_topic():
    q = "Explain the second point."
    plan = rewrite_query(q, [P], [user("1. PCA\n2. SVD")])
    assert "SVD" in plan.retrieval_query and "PCA" not in plan.retrieval_query
    assert rewrite_query(q, [P], [user("1. PCA\n3. SVD")]).clarification


@pytest.mark.parametrize("value", [None, -1, 2, True, "fabricated text", RuntimeError("offline")])
def test_selector_failure_or_invalid_selection(value):
    selector = Mock(side_effect=value) if isinstance(value, Exception) else Mock(return_value=value)
    plan = rewrite_query("What about its results?", [P], [user("Describe A"), user("Describe B")],
                         select_topic=selector)
    assert plan.retrieval_query is None and plan.clarification
    selector.assert_called_once()


def test_optional_selector_is_extract_only():
    plan = rewrite_query("Explain that further.", [P], [user("Describe A"), user("Describe B")],
                         select_topic=lambda q, topics: 1)
    assert "Describe A" in plan.retrieval_query and "Describe B" not in plan.retrieval_query


def test_existing_retriever_call_contract():
    from inspect import signature
    from backend.app.retrieval.retriever import retrieve_evidence
    from backend.app.retrieval.hybrid import hybrid_search
    plan = rewrite_query("What is this paper about?", [P])
    for search in (retrieve_evidence, hybrid_search):
        bound = signature(search).bind(None, plan.paper_ids[0], plan.retrieval_query)
        assert bound.arguments["question"] == plan.retrieval_query
        assert signature(search).parameters["top_k"].default == 5
