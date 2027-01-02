# Provider Configuration (reconciled)
Selectors: LLM_PROVIDER=ollama (generation) · EMBEDDING_PROVIDER=ollama (embeddings), independent.
Ollama: OLLAMA_BASE_URL=http://host.docker.internal:11434 · OLLAMA_MODEL=qwen2.5:3b · OLLAMA_EMBED_MODEL=nomic-embed-text (768-dim).
Optional cloud: GEMINI_ENABLED=false · GEMINI_API_KEY= (empty) · GEMINI_MODEL=gemini-1.5-flash · OPENAI_API_KEY= (empty; OpenAI vars preserved).
Existing OLLAMA_*/OPENAI_* names were extended rather than duplicated; no parallel config system introduced.
Verified behaviors: startup succeeds with both cloud keys empty; resolution asserts ollama/qwen2.5:3b and nomic-embed-text/768; Gemini disabled; selecting an unconfigured provider fails loudly with no fallback; secrets redacted in errors/logs; live smoke produced a real 768-dim embedding and generated text (07-startup-nokeys.log).
Live-stack reproduction: docker-compose.ollama.yml + env.ollama.example (sanitized; cloud keys empty) committed in-repo.
