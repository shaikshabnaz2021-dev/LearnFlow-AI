# Architecture Decisions Consumed/Reaffirmed
- Provider strategy per approved M3 brief: Ollama default local provider; Gemini optional cloud provider behind GEMINI_ENABLED; OpenAI preserved optional; no silent paid fallback (negative path raises ConfigurationError naming the provider). No new ADRs created; existing decision log untouched.
- Deterministic FSRS preserved: golden suite 19/19 PASS after only a lambda-to-ternary cleanup; scheduling remains algorithmic, never model-generated.
- LangGraph orchestration and agents preserved; only provider transport changed beneath the gateway.
- Embedding model identity recorded per vector via additive migration 017 (embedding_versions) instead of truncating/padding vectors or mutating existing embeddings.
- ADR-011 unchanged: screens ship under the recorded pattern-reuse exception; Stitch exploration remains non-canonical; Figma promotion still pending.
