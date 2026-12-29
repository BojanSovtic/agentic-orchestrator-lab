# 10: Postponed topics

This document lists what you can safely ignore for now, why, and when it would become worth learning.

As of 2026-12-29. When you feel the urge to add one of these, check this list first.

| Topic | Why postponed | Revisit when | Backlog |
| --- | --- | --- | --- |
| Real GitHub integration (issues, PRs) | Credentials plus externally visible actions add risk before the core is safe | After Stage 5; read-only first, throwaway repository | O1 |
| HTTP API (FastAPI), multi-user auth, tenant isolation, API rate limiting | No consumer for an API yet; the CLI teaches the same orchestration | When you want to practise authN/authZ hands-on | O2 |
| Web UI | Frontend work you already know; no orchestration learning | Probably never for this project | |
| Long-term memory (LangGraph Store), vector databases, RAG | Not needed for a small fixture repository; adds memory-poisoning risk | If you build retrieval over a larger codebase | |
| A2A (agent-to-agent protocol), distributed agents | Cross-organisation agent communication; typed shared state covers our needs | If a job requires it; the archived guide G01 explains the concept | |
| Hosted tracing (LangSmith, Langfuse) | Sends data out or needs extra infrastructure; own logs and audit suffice | When comparing tooling, or in a job that uses them | |
| OpenTelemetry | Valuable, but our own event log comes first | After S7.1 | O3 |
| CI pipeline (GitHub Actions) | You already know CI from Pet Adoption; no new learning | When the repository goes public | |
| Deployment, containers for the app itself | No users; no learning objective | Not planned | |
| Local models (Ollama), GPUs, fine-tuning | Explicitly excluded; not needed | Not planned | |
| A second orchestration framework | Splits focus | After Stage 8, maybe Pydantic AI for comparison | |
| Durable execution engines (Temporal, DBOS) | Our own journal (Stage 5) and LangGraph checkpoints (Stage 8) cover the concepts | If a job uses them | |
| Our own MCP server | Already built in an earlier project; adds a process boundary | Reconsider before S7.2 (ADR-010) | O9 |
| MCP over HTTP with OAuth 2.1 | stdio is local and needs no auth; remote MCP is a separate topic | After O9 | O5 |
| Second provider, hash-chained audit log, secret-pattern scanning and `pip-audit` | Useful, but not needed for the core learning goals | After the stage listed in the backlog | O7, O8, O10 |
| Stronger sandboxes (gVisor, Firecracker, remote sandboxes) | Docker with strict flags is adequate for the lab | When discussing production design | |
| Guardrail classifier models | Probabilistic; defense in depth only | After Stage 7, as an experiment measured with the injection tests | |
| Prompt optimization frameworks (DSPy and similar) | Optimizes quality, not orchestration | Not planned | |
| LLM-as-judge evaluations | Deterministic metrics first; judges need their own validation | After S7.2, if a metric can't be made deterministic | |
| Streaming output to the terminal | Cosmetic | Any time, 30 minutes | |
