"""Old name, kept as a door: the search over the 78 entries lives in medical_safety/topics.py since separation step SEP-2 (docs/architecture/MEDICAL_SAFETY_INTERFACE.md)."""
from medical_safety.topics import (  # noqa: F401
    DEFAULT_KB_PATH,
    Document,
    KnowledgeBaseError,
    KnowledgeRetriever,
    Match,
    load_knowledge_base,
)
