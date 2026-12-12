# ADDENDUM — RESEARCH CHAT CONVERSATION CONTINUITY & BACKEND INTEGRATION

## A. Core Research Chat Requirement

Research Chat must behave as a persistent conversational application similar to WhatsApp/ChatGPT.

A conversation is not a collection of independent questions. It contains multiple user messages, assistant responses and research runs.

The user must be able to:
- Create multiple independent conversations.
- Send multiple questions in the same conversation.
- Ask contextual follow-up questions referring to earlier messages and answers.
- Close, refresh or reopen the application without losing conversation history.
- Reopen an exact conversation from History and continue it.
- Preserve previous answers, citations, evidence, selected papers and research traces.
- Rename automatically generated conversation titles.

## B. Two Existing Research Paths — Integration Requirement

The audit identified two disconnected research paths:

1. Simple RAG:
   - Uses POST /conversations/{id}/messages.
   - Has partial conversation persistence.
   - Does not adequately use previous conversation context.
   - Is not the frontend's active research path.

2. LangGraph Multi-Agent:
   - Uses POST /research/graph/query/stream.
   - Is currently used by the frontend.
   - Runs the seven-stage research workflow.
   - Is not connected to persistent Conversation records.
   - Frontend messages currently remain in React state and disappear after refresh.

Required outcome:
- Connect the persistent conversation/message lifecycle to the LangGraph research workflow.
- Do not maintain two independent implementations of the research execution path.
- Preserve the existing seven-stage LangGraph architecture.
- Reuse existing services, models and APIs where appropriate.
- Do not rebuild working RAG, ingestion, embedding or Chroma components.

## C. Conversation Context and Follow-up Questions

The system must load relevant previous conversation messages when processing a follow-up.

Example:
1. User: Explain the methodology in Paper A.
2. Assistant: Provides a cited explanation.
3. User: What are its limitations?
4. Assistant: Understands the reference to Paper A and the previously discussed methodology.

Requirements:
- Pass appropriate conversation context to the Planner and Reasoner.
- Support references such as "that paper", "the previous result", "the second method" and "explain that further".
- Maintain relevant context without blindly sending the entire conversation indefinitely.
- Introduce context summarization or truncation only where needed and preserve important research details.
- Distinguish previous conversation messages from verified research evidence.
- Retrieve and validate new evidence when the follow-up requires it.
- Preserve previous research runs and their citations.

## D. Conversation and Research Identity

Keep these identities distinct:

- conversation_id: identifies the persistent chat.
- run_id: identifies one research request within the chat.
- thread_id: identifies the LangGraph execution/checkpoint thread.

A conversation contains many messages. Each research request has its own run, answer, evidence, citations and trace.

## E. Multi-Paper and Library-Wide Research

Support:
- Single-paper conversations.
- Multiple selected papers in one conversation.
- Library-wide research over the user's available papers.

Store separately:
1. Papers selected for the conversation.
2. Papers actually retrieved and used for each research run.

Ensure conversation paper selections are passed correctly to the retrieval workflow. Do not rely on a single paper_id where multiple selected papers are supported.

## F. Phase-Wise Implementation Additions

### Phase 5 — LangGraph Workflow Integration
- Connect conversation message creation to the existing LangGraph execution path.
- Unify research execution so the frontend does not use an independent, non-persistent research path.
- Extend and validate ResearchState for conversation context and paper scope.
- Maintain distinct conversation_id, run_id and thread_id.
- Fix multi-paper workflow inputs.
- Verify every stage receives and returns the correct state.
- Handle concurrent messages and duplicate requests safely.

### Phase 6 — Conversation Context, Persistence and Reliability
- Load relevant prior conversation history for follow-up questions.
- Pass context to Planner and Reasoner.
- Separate conversation context from retrieved evidence.
- Persist user messages, assistant responses, runs, answers, citations, evidence and traces.
- Store selected conversation papers separately from per-run retrieved papers.
- Include user_id ownership in the persistence model.
- Store generated and user-renamed conversation titles.
- Recover conversation and research state after application restart.
- Complete citation claim-to-evidence mapping.
- Add duplicate-request protection, failure recovery and PostgreSQL restart tests.

### Phase 7 — Research Chat and History Frontend Integration
- Connect Research Chat to the persistent Conversation API and LangGraph workflow.
- Remove reliance on React-only message state as the source of conversation history.
- Implement new conversation creation.
- Implement multi-message conversation support.
- Implement History listing and reopening.
- Implement conversation continuation and renaming.
- Restore messages, answers, citations and paper context on refresh.
- Implement single-paper, multi-paper and library-wide selection.
- Implement loading, error, retry and empty states.
- Preserve SSE progress, citations, evidence panels and PDF navigation.
- Test complete browser-to-API-to-database conversation journeys.

## G. Required Conversation Acceptance Tests

1. Create a conversation and send multiple questions.
2. Verify all messages belong to the same conversation_id.
3. Verify every research request has its own run_id and trace.
4. Ask a follow-up using a pronoun or reference to an earlier answer.
5. Verify the workflow receives the relevant conversation context.
6. Verify previous assistant responses are not treated as automatically verified evidence.
7. Select multiple papers and verify the retrieval workflow receives all selected papers.
8. Verify selected conversation papers and per-run retrieved papers are stored separately.
9. Refresh the browser and restore the exact conversation.
10. Navigate away, reopen it from History and continue.
11. Restart the backend and verify persistence and recovery.
12. Verify titles are generated and can be renamed.
13. Verify messages, citations, evidence and traces remain associated with their correct runs.
14. Verify user ownership and access isolation.

## H. Phase Status Rules

Do not mark a feature complete merely because:
- Its API returns HTTP 200.
- A database table exists.
- A frontend component renders.
- Unit tests pass while the real integration path remains disconnected.

Classify requirements as specified, implemented, tested, accepted or production-ready.

A phase is accepted only when its required end-to-end behaviour has been demonstrated.