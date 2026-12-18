"""Compilation and invocation of the question-answering graph.

Shape of the graph (note the cycle ``refine_query -> retrieve_context``)::

    START -> validate_question --cond--> classify_intent --cond--> retrieve_context
                  |                          |                          |
                  v                          v                          v (cond)
           invalid_question               greeting                 generate_answer
                  |                          |                          |
                 END                        END                     assess_answer
                                                                        |
                                                       (cond) ----------+---------
                                                         |                       |
                                                   refine_query --> retrieve_context
                                                                                 |
                                                                                END
"""

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.question_answering.nodes import (
    assess_answer,
    classify_intent,
    generate_answer,
    greeting_node,
    invalid_question,
    refine_query,
    retrieve_context,
    unsupported_node,
    validate_question,
)
from app.question_answering.routing import (
    route_after_assessment,
    route_after_intent,
    route_after_retrieval,
    route_after_validation,
)
from app.question_answering.state import QaState
from app.shared.schemas import AnswerResponse, SourceReference


def build_question_answering_graph(checkpointer: Any = None):
    """Build and compile the question-answering graph."""

    builder = StateGraph(QaState)

    builder.add_node("validate_question", validate_question)
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("invalid_question", invalid_question)
    builder.add_node("greeting", greeting_node)
    builder.add_node("retrieve_context", retrieve_context)
    builder.add_node("unsupported", unsupported_node)
    builder.add_node("generate_answer", generate_answer)
    builder.add_node("assess_answer", assess_answer)
    builder.add_node("refine_query", refine_query)

    builder.add_edge(START, "validate_question")

    builder.add_conditional_edges(
        "validate_question",
        route_after_validation,
        {"classify_intent": "classify_intent", "invalid_question": "invalid_question"},
    )
    builder.add_edge("invalid_question", END)

    builder.add_conditional_edges(
        "classify_intent",
        route_after_intent,
        {"greeting": "greeting", "retrieve_context": "retrieve_context"},
    )
    builder.add_edge("greeting", END)

    builder.add_conditional_edges(
        "retrieve_context",
        route_after_retrieval,
        {"generate_answer": "generate_answer", "unsupported": "unsupported"},
    )
    builder.add_edge("unsupported", END)

    builder.add_edge("generate_answer", "assess_answer")

    builder.add_conditional_edges(
        "assess_answer",
        route_after_assessment,
        {"refine_query": "refine_query", "done": END},
    )

    # The cycle: refine -> retrieve again. It terminates thanks to the
    # attempt budget checked in route_after_assessment.
    builder.add_edge("refine_query", "retrieve_context")

    return builder.compile(checkpointer=checkpointer)


# Compiled once; the API and tests reuse the same runnable object.
question_answering_graph = build_question_answering_graph()


def answer_question(question: str) -> AnswerResponse:
    """Invoke the graph and map the final state to the public response schema."""

    final_state = question_answering_graph.invoke(
        {"question": question, "attempts": 0, "status": "pending"}
    )

    status = final_state.get("status", "error")
    if status not in {"answered", "unsupported", "invalid", "error"}:
        status = "error"

    sources = [
        SourceReference(id=chunk["id"], title=chunk["title"])
        for chunk in final_state.get("retrieved", [])
    ]

    return AnswerResponse(
        question=final_state.get("question", question),
        answer=final_state.get("answer", ""),
        intent=final_state.get("intent", "unknown"),
        status=status,
        sources=sources,
        used_llm=bool(final_state.get("used_llm")),
        llm_error=final_state.get("llm_error"),
        attempts=int(final_state.get("attempts", 1)),
    )
