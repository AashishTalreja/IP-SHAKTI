"""
Conditional edge functions for the LangGraph StateGraph.

These are pure functions: (AgentState) -> str (next node name).
They contain no side-effects and no LLM calls.
"""

from __future__ import annotations

import re
from graph.state import AgentState


def after_intent(state: AgentState) -> str:
    """
    After detect_intent, route based on query_intent:

    - "informational" → "supervisor"
      Skip formulation classification and start research.

    - "classification" | "unknown" (or anything else) → "auto_classify"
      Infer a category from the query; unresolved categories proceed as unknown.
    """
    intent = state.get("query_intent", "unknown")

    # Greeting already answered by detect_intent — nothing to research.
    if intent == "greeting":
        return "log_and_serve"

    # If detect_intent already resolved to informational, skip classification
    if intent == "informational":
        return "supervisor"

    # For explicit classification requests AND ambiguous queries, infer a
    # category before research.
    return "auto_classify"


def after_classify(state: AgentState) -> str:
    """
    After classify_formulation, route to research or end defensively:

    1. "classification_failed"
       Legacy state from older sessions.
       → END this turn.

    2. "supervisor"
       A category was inferred or marked unknown.
       → proceed to supervisor to decompose the query into tasks.

    3. "__end__"
       Defensive fallback for incomplete state.
    """
    category = state.get("formulation_category")
    if category == "classification_failed":
        return "classification_failed"

    if category is not None:
        return "supervisor"

    # Defensive fallback for incomplete state; normal classification sets "unknown".
    return "__end__"


def after_worker(state: AgentState) -> str:
    """
    After a worker executes a task, loop back if more tasks remain,
    otherwise proceed to evidence verification.
    """
    idx = state.get("worker_index", 0)
    tasks = state.get("research_tasks", [])
    
    if idx < len(tasks):
        return "worker"
    return "evidence_verification"


def after_verification(state: AgentState) -> str:
    """
    After evidence_verification:
      - Preserve an upstream safety refusal without attempting web fallback.
      - If any task lacks sufficient corpus evidence, search the web to fill the gap.
      - Otherwise, proceed to generate using the corpus evidence.
    """
    if state.get("hard_refusal"):
        return "log_and_serve"
    if state.get("abstain") or state.get("insufficient_tasks"):
        return "live_registry_search"
        
    return "generate"

def after_validate(state: AgentState) -> str:
    """
    After validate_response:
    - If validation_feedback exists, loop back to generate to fix the issues.
    - Otherwise, proceed to score_confidence.
    """
    if state.get("validation_feedback"):
        return "generate"
    return "score_confidence"
