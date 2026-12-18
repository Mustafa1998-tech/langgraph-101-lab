"""Local knowledge base about LangGraph plus a small deterministic retriever.

The retriever is deliberately simple (token overlap with title/tags/content
weights). It is good enough to demonstrate how a LangGraph node reads from the
state, queries a resource and writes the result back -- without any external
service or embedding model.
"""

import re
from dataclasses import dataclass, field

from app.question_answering.state import RetrievedChunk

# Words that carry no meaning for retrieval. Includes English and a few Arabic
# question words so that Arabic questions can still match English documents.
STOPWORDS = {
    # English
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "from",
    "in", "into", "of", "on", "at", "to", "is", "are", "was", "were", "be",
    "been", "being", "do", "does", "did", "done", "can", "could", "should",
    "would", "will", "shall", "may", "might", "must", "have", "has", "had",
    "i", "you", "he", "she", "it", "we", "they", "me", "my", "your", "our",
    "this", "that", "these", "those", "there", "here", "what", "which", "who",
    "whom", "whose", "when", "where", "why", "how", "about", "with", "without",
    "between", "across", "per", "as", "by", "not", "no", "yes", "so", "than",
    # Arabic
    "ما", "ماذا", "كيف", "لماذا", "متى", "أين", "هل", "من", "في", "على", "عن",
    "إلى", "الى", "هو", "هي", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي",
    "مع", "بين", "كيفية", "هناك", "ثم", "أو", "او", "و",
}

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+|[\u0600-\u06FF]+")


def tokenize(text: str) -> list[str]:
    """Lower-case tokens: latin words/numbers or Arabic words."""

    return _TOKEN_PATTERN.findall(text.lower())


def significant_tokens(text: str) -> list[str]:
    """Tokens minus stopwords and single characters."""

    return [t for t in tokenize(text) if t not in STOPWORDS and len(t) > 1]


@dataclass(frozen=True)
class KnowledgeDocument:
    """A short, self-contained explanation of one LangGraph concept."""

    id: str
    title: str
    content: str
    tags: tuple[str, ...] = field(default_factory=tuple)


KNOWLEDGE_BASE: tuple[KnowledgeDocument, ...] = (
    KnowledgeDocument(
        id="state-overview",
        title="State in LangGraph",
        tags=("state", "shared memory", "schema", "typeddict", "حالة", "الذاكرة المشتركة"),
        content=(
            "The state is the shared memory of a graph. You define its shape once "
            "(a TypedDict, dataclass or Pydantic model) and every node receives the "
            "current state and returns a partial update. LangGraph merges each update "
            "into the state after the node finishes, so nodes never mutate the state "
            "dictionary in place."
        ),
    ),
    KnowledgeDocument(
        id="reducers",
        title="Reducers and Annotated",
        tags=("reducer", "annotated", "operator.add", "accumulate", "messages", "دمج"),
        content=(
            "By default a returned value replaces the previous state value. A reducer "
            "changes that behaviour: field: Annotated[list, operator.add] appends new "
            "items instead of replacing the list. Reducers are how message histories "
            "accumulate across nodes."
        ),
    ),
    KnowledgeDocument(
        id="nodes",
        title="Nodes",
        tags=("node", "function", "vertex", "عقدة", "دالة"),
        content=(
            "A node is a plain Python function (sync or async) registered with "
            "add_node(). It takes the state and returns a dictionary of updates, or "
            "nothing if it has no updates. Nodes should stay small: one clear step "
            "each, such as validating input, calling a model or querying a database."
        ),
    ),
    KnowledgeDocument(
        id="edges",
        title="Edges, START and END",
        tags=("edge", "start", "end", "linear", "حافة", "خطي"),
        content=(
            "Edges connect nodes and decide what runs next. START is the virtual "
            "entry point of the graph and END is the virtual exit. A sequence of "
            "unconditional edges forms a linear workflow: START -> node_a -> node_b -> END."
        ),
    ),
    KnowledgeDocument(
        id="conditional-edges",
        title="Conditional edges",
        tags=("conditional", "router", "branch", "routing", "حافة شرطية", "توجيه"),
        content=(
            "add_conditional_edges(node, router) attaches a router function that "
            "reads the state and returns the name of the next node (or END). This is "
            "how a graph branches: success versus error, greeting versus retrieval, "
            "continue the loop versus stop. The router should only decide; business "
            "logic belongs in the nodes."
        ),
    ),
    KnowledgeDocument(
        id="stategraph",
        title="StateGraph",
        tags=("stategraph", "builder", "graph api", "رسم بياني", "مخطط"),
        content=(
            "StateGraph is the builder class of the Graph API. You instantiate it "
            "with your state schema, add nodes and edges, and finally compile it. "
            "It does not run anything by itself; it only describes the workflow."
        ),
    ),
    KnowledgeDocument(
        id="compile",
        title="Compiling a graph",
        tags=("compile", "validation", "runnable", "تجميع", "بناء"),
        content=(
            "compile() validates the graph and returns an executable runnable. It "
            "checks the structure -- for example that every edge points at a known "
            "node -- and freezes the workflow. You can optionally pass a checkpointer "
            "or interrupt settings at compile time. A common mistake is editing the "
            "builder after compiling and expecting the compiled graph to change."
        ),
    ),
    KnowledgeDocument(
        id="invoke",
        title="Invoking a compiled graph",
        tags=("invoke", "runnable", "input", "output", "استدعاء", "تنفيذ"),
        content=(
            "graph.invoke(input) runs the workflow once with the given initial state "
            "and returns the final state. Streaming variants (stream, astream) expose "
            "intermediate updates step by step. Each invocation is independent unless "
            "a checkpointer plus a thread_id is used."
        ),
    ),
    KnowledgeDocument(
        id="checkpointing",
        title="Checkpointing and persistence",
        tags=(
            "checkpointer", "persistence", "memory", "inmemorysaver", "thread_id",
            "resume", "ذاكرة", "استمرارية", "حفظ",
        ),
        content=(
            "A checkpointer saves the state after every step, keyed by a thread_id. "
            "With InMemorySaver the history lives in process memory; SQLite or Postgres "
            "savers persist it across restarts. Checkpointing enables resuming a run, "
            "inspecting past states, human-in-the-loop interrupts and time travel."
        ),
    ),
    KnowledgeDocument(
        id="cycles",
        title="Cycles and termination",
        tags=("cycle", "loop", "recursion_limit", "termination", "حلقة", "دورة"),
        content=(
            "Graphs may contain cycles: a node can route back to an earlier node. "
            "Every cycle needs a termination condition -- for example a maximum number "
            "of attempts in the state, or a router that returns END when the answer is "
            "good enough. LangGraph also enforces a recursion_limit (default 25) as a "
            "safety net against infinite loops."
        ),
    ),
    KnowledgeDocument(
        id="error-handling",
        title="Error handling in graphs",
        tags=("error", "exception", "fallback", "try", "معالجة الأخطاء", "خطأ"),
        content=(
            "Nodes should convert expected failures into state updates (an error code "
            "and a safe message) instead of crashing the whole run. Unexpected "
            "exceptions can be caught inside a node, or handled with LangGraph's "
            "retry policy. Conditional edges then route the error state to a cleanup "
            "or fallback node so the caller always receives a structured response."
        ),
    ),
    KnowledgeDocument(
        id="langgraph-vs-langchain",
        title="LangGraph versus LangChain",
        tags=("langchain", "difference", "orchestration", "agents", "فرق", "مقارنة"),
        content=(
            "LangChain provides model integrations, messages, prompts and tool "
            "abstractions. LangGraph is the low-level orchestration layer: it runs your "
            "nodes as a stateful graph with persistence, streaming and human-in-the-loop. "
            "They are separate libraries -- LangGraph can be used without LangChain -- "
            "but they compose well: a LangGraph node often calls a LangChain chat model."
        ),
    ),
)


def matches_token(token: str, keyword: str) -> bool:
    """Small fuzzy match so 'checkpointing' matches 'checkpoint'."""

    if token == keyword:
        return True
    if len(token) >= 4 and len(keyword) >= 4:
        return token.startswith(keyword) or keyword.startswith(token)
    return False


def score_document(document: KnowledgeDocument, tokens: list[str]) -> float:
    """Weighted overlap: title 3, tags 2, content 1."""

    title_tokens = significant_tokens(document.title)
    tag_tokens = [t for tag in document.tags for t in significant_tokens(tag)]
    content_tokens = significant_tokens(document.content)

    score = 0.0
    for token in tokens:
        if any(matches_token(token, k) for k in title_tokens):
            score += 3
        elif any(matches_token(token, k) for k in tag_tokens):
            score += 2
        elif any(matches_token(token, k) for k in content_tokens):
            score += 1
    return score


def retrieve(question: str, extra_terms: list[str] | None = None, limit: int = 3) -> list[RetrievedChunk]:
    """Return the best matching documents, best first, ignoring zero scores."""

    tokens = significant_tokens(question) + [
        t for term in (extra_terms or []) for t in significant_tokens(term)
    ]

    scored = [(doc, score_document(doc, tokens)) for doc in KNOWLEDGE_BASE]
    scored = [(doc, score) for doc, score in scored if score > 0]
    scored.sort(key=lambda item: (-item[1], item[0].id))

    return [
        RetrievedChunk(id=doc.id, title=doc.title, content=doc.content, score=score)
        for doc, score in scored[:limit]
    ]
