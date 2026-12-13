# ADR-002: Controlled LangGraph State Machine vs Unrestricted Agent Loop

## Context
Unrestricted autonomous ReAct loops risk infinite iterations, unpredictable tool calls, and excessive agency on sensitive operations.

## Decision
Implement an explicit LangGraph `StateGraph` (`authorize_and_guard -> classify_route -> execute_tools -> synthesize_response -> validate_grounding -> finalize_and_audit`) with deterministic routing, RBAC permission checks per tool, bounded retries, and mandatory human approval before external notifications.

## Tradeoffs
- **Pros**: Predictable latency/cost, strict security boundaries, auditable state transitions, clean separation between internal read tools and external side effects.
- **Cons**: Adding a new workflow requires updating the router and tool registry rather than relying solely on open-ended LLM tool discovery.
