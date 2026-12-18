"""Conditional-edge functions of the question-answering workflow.

Each function reads the state and returns a node name. They are pure and
trivial to unit test -- the actual work happens in the nodes.
"""

from typing import Literal

from app.question_answering.nodes import MAX_RETRIEVAL_ATTEMPTS, COVERAGE_THRESHOLD
from app.question_answering.state import QaState


def route_after_validation(state: QaState) -> Literal["classify_intent", "invalid_question"]:
    return "classify_intent" if state.get("is_valid") else "invalid_question"


def route_after_intent(state: QaState) -> Literal["greeting", "retrieve_context"]:
    return "greeting" if state.get("intent") == "greeting" else "retrieve_context"


def route_after_retrieval(state: QaState) -> Literal["generate_answer", "unsupported"]:
    return "generate_answer" if state.get("retrieved") else "unsupported"


def route_after_assessment(state: QaState) -> Literal["refine_query", "done"]:
    """Cycle decision -- this is the termination condition of the loop.

    Stop when the context is good enough, when the attempt budget is exhausted,
    or when there is nothing to refine. Only then may the graph loop back.
    """

    if not state.get("retrieved"):
        return "done"
    if int(state.get("attempts", 0)) >= MAX_RETRIEVAL_ATTEMPTS:
        return "done"
    if float(state.get("coverage", 0.0)) >= COVERAGE_THRESHOLD:
        return "done"
    return "refine_query"
