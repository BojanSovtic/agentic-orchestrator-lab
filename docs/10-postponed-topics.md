# 10: Postponed topics

This document lists what you can safely ignore for now, why, and when it would become worth learning.

As of 2026-12-23. When you feel the urge to add one of these, check this list first.

| Topic | Why postponed | Revisit when | Backlog |
| --- | --- | --- | --- |
| Real GitHub integration (issues, PRs) | Credentials plus externally visible actions add risk before the core is safe | After v0.2; read-only first, throwaway repository | T8.1 |
| HTTP API (FastAPI), multi-user auth, tenant isolation, API rate limiting | No consumer for an API yet; the CLI teaches the same orchestration | When you want to practise authN/authZ hands-on | T8.2 |
| Web UI | Frontend work you already know; no orchestration learning | Probably never for this project | |
| Long-term memory (LangGraph Store), vector databases, RAG | Not needed for a small fixture repository; adds memory-poisoning risk | If you build retrieval over a larger codebase | |
| A2A (agent-to-agent protocol), distributed agents | Cross-organisation agent communication; typed shared state covers our needs | If a job requires it; understand the concept from G01 | |
| Hosted tracing (LangSmith, Langfuse) | Sends data out or needs extra infrastructure; own logs and audit suffice | When comparing tooling, or in a job that uses them | |
| OpenTelemetry | Valuable, but logs and audit come first | After T6.1 | T8.3 |
| CI pipeline (GitHub Actions) | You already know CI from Pet Adoption; no new learning | When the repository goes public | |
| Deployment, containers for the app itself | No users; no learning objective | Not planned | |
| Local models (Ollama), GPUs, fine-tuning | Explicitly excluded; not needed | Not planned | |
| A second orchestration framework | Splits focus | After v1.0, maybe Pydantic AI for comparison | |
| Durable execution engines (Temporal, DBOS) | LangGraph checkpoints cover the concepts | If a job uses them | |
| MCP over HTTP with OAuth 2.1 | stdio is local and needs no auth; remote MCP is a separate topic | After T2.4 | T8.5 |
| Stronger sandboxes (gVisor, Firecracker, remote sandboxes) | Docker with strict flags is adequate for the lab | When discussing production design | |
| Guardrail classifier models | Probabilistic; defense in depth only | After v1.0, as an experiment measured with the red-team suite | |
| Prompt optimization frameworks (DSPy and similar) | Optimizes quality, not orchestration | Not planned | |
| LLM-as-judge evaluations | Deterministic metrics first; judges need their own validation | After T6.2, if a metric can't be made deterministic | |
| Streaming output to the terminal | Cosmetic | Any time, 30 minutes | |
