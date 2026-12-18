"""Educational authentication workflow built with LangGraph.

WARNING: this is a teaching implementation, not production authentication.
"""

from app.authentication.workflow import authentication_graph, authenticate

__all__ = ["authentication_graph", "authenticate"]
