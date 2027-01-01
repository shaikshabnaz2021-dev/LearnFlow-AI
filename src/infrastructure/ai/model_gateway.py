# LearnFlow AI - ModelGateway
# Provider-neutral LLM/Embedding interface with cost tracking, budgets, egress control

import time
from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from dataclasses import dataclass

import httpx
import openai

from src.shared import get_logger, settings
from src.shared.exceptions import (
    ConfigurationError,
    ProviderAuthFailedError,
    ProviderQuotaExceededError,
    ProviderUnavailableError,
)

logger = get_logger("model_gateway")


@dataclass
class ModelCallResult:
    """Result of a model call with metadata."""

    content: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    cost_usd: float
    finish_reason: str


@dataclass
class EmbeddingResult:
    """Result of an embedding call."""

    embedding: list[float]
    model: str
    input_tokens: int
    latency_ms: int
    cost_usd: float


class ModelProvider(ABC):
    """Abstract base class for model providers."""

    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs,
    ) -> ModelCallResult:
        """Generate completion."""

    @abstractmethod
    async def complete_stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """Stream completion."""

    @abstractmethod
    async def embed(
        self,
        texts: list[str],
        model: str,
        dimensions: int | None = None,
    ) -> list[list[float]]:
        """Generate embeddings for multiple texts."""

    @abstractmethod
    def estimate_cost(self, model: str, input_tokens: int, output_tokens: int = 0) -> float:
        """Estimate cost in USD."""


class OpenAIProvider(ModelProvider):
    """OpenAI API provider."""

    def __init__(self, api_key: str, organization: str | None = None):
        self.client = openai.AsyncOpenAI(
            api_key=api_key,
            organization=organization,
            timeout=httpx.Timeout(60.0, connect=10.0),
        )
        self._cost_cache: dict[str, dict] = {}

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs,
    ) -> ModelCallResult:
        start = time.time()

        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=stream,
                **kwargs,
            )

            latency_ms = int((time.time() - start) * 1000)

            if stream:
                # For streaming, we return a different structure
                raise NotImplementedError("Use complete_stream for streaming")

            choice = response.choices[0]
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens

            return ModelCallResult(
                content=choice.message.content or "",
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                cost_usd=self.estimate_cost(model, input_tokens, output_tokens),
                finish_reason=choice.finish_reason or "stop",
            )

        except openai.RateLimitError as e:
            logger.warning("OpenAI rate limit", error=str(e))
            raise ProviderQuotaExceededError("OpenAI rate limit exceeded")
        except openai.AuthenticationError as e:
            logger.error("OpenAI auth failed", error=str(e))
            raise ProviderAuthFailedError("OpenAI authentication failed")
        except openai.APIError as e:
            logger.error("OpenAI API error", error=str(e))
            raise ProviderUnavailableError(f"OpenAI API error: {e!s}")
        except Exception as e:
            logger.error("OpenAI unexpected error", error=str(e))
            raise ProviderUnavailableError(f"OpenAI error: {e!s}")

    async def complete_stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """Stream completion tokens."""
        try:
            stream = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True,
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error("OpenAI streaming error", error=str(e))
            raise ProviderUnavailableError(f"OpenAI streaming error: {e!s}")

    async def embed(
        self,
        texts: list[str],
        model: str,
        dimensions: int | None = None,
    ) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        start = time.time()

        try:
            # OpenAI batch embedding
            response = await self.client.embeddings.create(
                model=model,
                input=texts,
                dimensions=dimensions,
            )

            latency_ms = int((time.time() - start) * 1000)

            embeddings = [item.embedding for item in response.data]

            # Log cost
            input_tokens = response.usage.total_tokens
            cost = self.estimate_cost(model, input_tokens)
            logger.debug(
                "OpenAI embeddings generated",
                count=len(texts),
                tokens=input_tokens,
                cost=cost,
                latency=latency_ms,
            )

            return embeddings

        except openai.RateLimitError:
            raise ProviderQuotaExceededError("OpenAI rate limit exceeded")
        except openai.AuthenticationError:
            raise ProviderAuthFailedError("OpenAI authentication failed")
        except Exception as e:
            logger.error("OpenAI embedding error", error=str(e))
            raise ProviderUnavailableError(f"OpenAI embedding error: {e!s}")

    def estimate_cost(self, model: str, input_tokens: int, output_tokens: int = 0) -> float:
        """Estimate cost in USD based on model pricing."""
        # Pricing as of 2024 (per 1M tokens)
        pricing = {
            "gpt-4o": {"input": 5.00, "output": 15.00},
            "gpt-4o-mini": {"input": 0.15, "output": 0.60},
            "gpt-4-turbo": {"input": 10.00, "output": 30.00},
            "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
            "text-embedding-3-small": {"input": 0.02, "output": 0},
            "text-embedding-3-large": {"input": 0.13, "output": 0},
            "text-embedding-ada-002": {"input": 0.10, "output": 0},
        }

        model_pricing = pricing.get(model, pricing["gpt-4o-mini"])
        input_cost = (input_tokens / 1_000_000) * model_pricing["input"]
        output_cost = (output_tokens / 1_000_000) * model_pricing["output"]
        return input_cost + output_cost


class OllamaProvider(ModelProvider):
    """Ollama local inference provider."""

    def __init__(self, base_url: str = "http://host.docker.internal:11434"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(base_url=base_url, timeout=120.0)

    async def _health_check(self) -> bool:
        """Check if Ollama is reachable."""
        try:
            response = await self.client.get("/api/tags", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs,
    ) -> ModelCallResult:
        start = time.time()

        try:
            payload = {
                "model": model,
                "messages": messages,
                "stream": stream,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": temperature,
                },
            }

            response = await self.client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

            latency_ms = int((time.time() - start) * 1000)

            return ModelCallResult(
                content=data.get("message", {}).get("content", ""),
                model=model,
                input_tokens=data.get("prompt_eval_count", 0),
                output_tokens=data.get("eval_count", 0),
                latency_ms=latency_ms,
                cost_usd=0.0,  # Local inference
                finish_reason=data.get("done_reason", "stop"),
            )

        except httpx.HTTPStatusError as e:
            logger.error("Ollama HTTP error", status=e.response.status_code)
            raise ProviderUnavailableError(
                f"Ollama error (HTTP {e.response.status_code}): {e.response.text}"
            )
        except Exception as e:
            logger.error("Ollama error", error=str(e))
            raise ProviderUnavailableError(f"Ollama error: {e!s}")

    async def complete_stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        async with self.client.stream(
            "POST",
            "/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": True,
                "options": {"num_predict": 4096, "temperature": temperature},
            },
        ) as response:
            async for line in response.aiter_lines():
                if line:
                    try:
                        import json

                        data = json.loads(line)
                        if "message" in data and "content" in data["message"]:
                            yield data["message"]["content"]
                    except json.JSONDecodeError:
                        pass

    async def embed(
        self,
        texts: list[str],
        model: str,
        dimensions: int | None = None,
    ) -> list[list[float]]:
        embeddings = []
        for text in texts:
            response = await self.client.post(
                "/api/embeddings",
                json={
                    "model": model,
                    "prompt": text,
                },
            )
            response.raise_for_status()
            data = response.json()
            embeddings.append(data["embedding"])
        return embeddings

    def estimate_cost(self, model: str, input_tokens: int, output_tokens: int = 0) -> float:
        return 0.0  # Local inference


class GeminiProvider(ModelProvider):
    """Google Gemini API provider."""

    def __init__(self, api_key: str):
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        self.client = genai
        self._cost_cache: dict[str, dict] = {}

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs,
    ) -> ModelCallResult:
        start = time.time()

        try:
            # Convert messages to Gemini format
            gemini_model = self.client.GenerativeModel(model)

            # Combine system and user messages
            system_prompt = ""
            user_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system_prompt = msg["content"]
                else:
                    user_messages.append(msg["content"])

            full_prompt = (
                f"{system_prompt}\n\n{' '.join(user_messages)}"
                if system_prompt
                else "\n".join(user_messages)
            )

            response = await gemini_model.generate_content_async(
                full_prompt,
                generation_config={
                    "max_output_tokens": max_tokens,
                    "temperature": temperature,
                },
            )

            latency_ms = int((time.time() - start) * 1000)

            # Extract text content
            content = ""
            if response.candidates and response.candidates[0].content:
                content = (
                    response.candidates[0].content.parts[0].text
                    if response.candidates[0].content.parts
                    else ""
                )

            # Estimate tokens (Gemini doesn't return exact counts in all cases)
            input_tokens = len(full_prompt) // 4  # rough estimate
            output_tokens = len(content) // 4

            return ModelCallResult(
                content=content,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                cost_usd=self.estimate_cost(model, input_tokens, output_tokens),
                finish_reason=response.candidates[0].finish_reason.name
                if response.candidates
                else "stop",
            )

        except Exception as e:
            logger.error("Gemini error", error=str(e))
            # Don't log the API key
            raise ProviderUnavailableError(f"Gemini error: {type(e).__name__}")

    async def complete_stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        try:
            gemini_model = self.client.GenerativeModel(model)

            system_prompt = ""
            user_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system_prompt = msg["content"]
                else:
                    user_messages.append(msg["content"])

            full_prompt = (
                f"{system_prompt}\n\n{' '.join(user_messages)}"
                if system_prompt
                else "\n".join(user_messages)
            )

            stream = await gemini_model.generate_content_async(
                full_prompt,
                generation_config={
                    "max_output_tokens": max_tokens,
                    "temperature": temperature,
                },
                stream=True,
            )

            async for chunk in stream:
                if chunk.candidates and chunk.candidates[0].content:
                    for part in chunk.candidates[0].content.parts:
                        if part.text:
                            yield part.text

        except Exception as e:
            logger.error("Gemini streaming error", error=str(e))
            raise ProviderUnavailableError(f"Gemini streaming error: {type(e).__name__}")

    async def embed(
        self,
        texts: list[str],
        model: str,
        dimensions: int | None = None,
    ) -> list[list[float]]:
        # Gemini embeddings via embed_content
        # Note: Gemini doesn't have a direct batch embed endpoint like OpenAI
        # This is a placeholder - would need actual Gemini embedding model
        embeddings = []
        for text in texts:
            try:
                result = await self.client.embed_content_async(
                    model=f"models/{model}",
                    content=text,
                )
                embeddings.append(result["embedding"])
            except Exception as e:
                logger.error("Gemini embedding error", error=str(e))
                raise ProviderUnavailableError(f"Gemini embedding error: {type(e).__name__}")
        return embeddings

    def estimate_cost(self, model: str, input_tokens: int, output_tokens: int = 0) -> float:
        # Gemini pricing (approximate, per 1M tokens)
        pricing = {
            "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
            "gemini-1.5-pro": {"input": 3.50, "output": 10.50},
            "gemini-1.0-pro": {"input": 0.50, "output": 1.50},
            "embedding-001": {"input": 0.02, "output": 0},
        }
        model_pricing = pricing.get(model, pricing["gemini-1.5-flash"])
        input_cost = (input_tokens / 1_000_000) * model_pricing["input"]
        output_cost = (output_tokens / 1_000_000) * model_pricing["output"]
        return input_cost + output_cost


class ModelGateway:
    """Provider-neutral ModelGateway with:
    - Capability-based routing (not model-specific)
    - Per-call budgets, timeouts, retries
    - Cost accounting and egress control
    - Provider failover (future)
    """

    # Capability profiles -> model mapping (will be dynamically resolved from settings)
    CAPABILITY_PROFILES: dict = {
        "text-gen/premium": {"provider": "openai", "model": "gpt-4o"},
        "text-gen/standard": {"provider": "openai", "model": "gpt-4o-mini"},
        "text-gen/cheap": {"provider": "openai", "model": "gpt-3.5-turbo"},
        "embedding/default": {"provider": "openai", "model": "text-embedding-3-small"},
        "embedding/high-quality": {"provider": "openai", "model": "text-embedding-3-large"},
    }

    def __init__(self):
        self.providers: dict[str, ModelProvider] = {}
        self._init_providers()
        self._call_log: list[dict] = []

    def _init_providers(self):
        """Initialize providers based on configuration."""
        # OpenAI (optional)
        if settings.OPENAI_API_KEY:
            self.providers["openai"] = OpenAIProvider(
                api_key=settings.OPENAI_API_KEY,
                organization=settings.OPENAI_ORGANIZATION,
            )
            logger.info("OpenAI provider initialized")

        # Ollama (default local provider)
        if settings.OLLAMA_BASE_URL:
            self.providers["ollama"] = OllamaProvider(settings.OLLAMA_BASE_URL)
            logger.info("Ollama provider initialized", base_url=settings.OLLAMA_BASE_URL)

        # Gemini (optional, only if explicitly enabled)
        if settings.GEMINI_ENABLED and settings.GEMINI_API_KEY:
            self.providers["gemini"] = GeminiProvider(settings.GEMINI_API_KEY)
            logger.info("Gemini provider initialized")

        if not self.providers:
            raise ConfigurationError(
                "No model providers configured. Set OPENAI_API_KEY, OLLAMA_BASE_URL, or GEMINI_API_KEY."
            )

    def _resolve_model(self, capability: str) -> tuple[str, str]:
        """Resolve capability to provider and model based on settings."""
        # Use settings to determine default provider
        if capability.startswith("text-gen"):
            provider_name = settings.LLM_PROVIDER
            if provider_name == "ollama":
                return "ollama", settings.OLLAMA_MODEL
            if provider_name == "gemini":
                if not settings.GEMINI_ENABLED or not settings.GEMINI_API_KEY:
                    raise ConfigurationError(
                        "Provider 'gemini' requested but not enabled/configured "
                        "(GEMINI_ENABLED=false or GEMINI_API_KEY unset). No fallback applied."
                    )
                return "gemini", settings.GEMINI_MODEL
            if provider_name == "openai":
                if not settings.OPENAI_API_KEY:
                    logger.warning("OpenAI requested but not configured, falling back to Ollama")
                    return "ollama", settings.OLLAMA_MODEL
                return "openai", settings.OPENAI_DEFAULT_MODEL
        elif capability.startswith("embedding"):
            provider_name = settings.EMBEDDING_PROVIDER
            if provider_name == "ollama":
                return "ollama", settings.OLLAMA_EMBED_MODEL
            if provider_name == "openai":
                if not settings.OPENAI_API_KEY:
                    logger.warning(
                        "OpenAI embeddings requested but not configured, falling back to Ollama"
                    )
                    return "ollama", settings.OLLAMA_EMBED_MODEL
                return "openai", settings.OPENAI_EMBEDDING_MODEL

        # Default fallback
        profile = self.CAPABILITY_PROFILES.get(capability)
        if not profile:
            profile = self.CAPABILITY_PROFILES["text-gen/standard"]
        return profile["provider"], profile["model"]

    def _get_provider(self, provider_name: str) -> ModelProvider:
        provider = self.providers.get(provider_name)
        if not provider:
            raise ConfigurationError(f"Provider '{provider_name}' not configured or unavailable")
        return provider

    async def complete(
        self,
        messages: list[dict[str, str]],
        capability: str = "text-gen/standard",
        max_tokens: int = 4096,
        temperature: float = 0.7,
        user_id: str | None = None,
        trace_id: str | None = None,
        **kwargs,
    ) -> ModelCallResult:
        """Generate completion with capability-based routing."""
        provider_name, model = self._resolve_model(capability)
        provider = self._get_provider(provider_name)

        logger.info(
            "ModelGateway completion", capability=capability, model=model, provider=provider_name
        )

        result = await provider.complete(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        # Log call for auditing/cost tracking
        self._log_call(
            capability=capability,
            provider=provider_name,
            model=model,
            result=result,
            user_id=user_id,
            trace_id=trace_id,
        )

        return result

    async def complete_stream(
        self,
        messages: list[dict[str, str]],
        capability: str = "text-gen/standard",
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """Stream completion tokens."""
        provider_name, model = self._resolve_model(capability)
        provider = self._get_provider(provider_name)

        async for token in provider.complete_stream(
            messages=messages,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
        ):
            yield token

    async def embed(
        self,
        texts: list[str],
        capability: str = "embedding/default",
        dimensions: int | None = None,
    ) -> list[list[float]]:
        """Generate embeddings."""
        provider_name, model = self._resolve_model(capability)
        provider = self._get_provider(provider_name)

        # Validate input
        if not texts:
            return []

        # Batch size limit (OpenAI max 2048)
        batch_size = 100
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            embeddings = await provider.embed(batch, model, dimensions)
            all_embeddings.extend(embeddings)

        return all_embeddings

    async def embed_batch(
        self,
        texts: list[str],
        model: str = "text-embedding-3-small",
        dimensions: int | None = None,
    ) -> list[list[float]]:
        """Direct batch embedding with explicit model."""
        # Use embedding provider from settings
        provider_name = settings.EMBEDDING_PROVIDER
        provider = self._get_provider(provider_name)
        return await provider.embed(texts, model, dimensions)

    def estimate_cost(self, capability: str, input_tokens: int, output_tokens: int = 0) -> float:
        """Estimate cost for a capability."""
        _, model = self._resolve_model(capability)
        provider_name = (
            settings.LLM_PROVIDER
            if capability.startswith("text-gen")
            else settings.EMBEDDING_PROVIDER
        )
        provider = self._get_provider(provider_name)
        return provider.estimate_cost(model, input_tokens, output_tokens)

    def _log_call(
        self,
        capability: str,
        provider: str,
        model: str,
        result: ModelCallResult,
        user_id: str | None = None,
        trace_id: str | None = None,
    ):
        """Log model call for auditing and cost tracking."""
        log_entry = {
            "timestamp": time.time(),
            "capability": capability,
            "provider": provider,
            "model": model,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": result.latency_ms,
            "cost_usd": result.cost_usd,
            "finish_reason": result.finish_reason,
            "user_id": user_id,
            "trace_id": trace_id,
        }
        self._call_log.append(log_entry)
        logger.info("ModelGateway call", **log_entry)

    def get_call_logs(self, user_id: str | None = None, since: float | None = None) -> list[dict]:
        """Get call logs for user/time range."""
        logs = self._call_log
        if user_id:
            logs = [entry for entry in logs if entry.get("user_id") == user_id]
        if since:
            logs = [entry for entry in logs if entry["timestamp"] >= since]
        return logs

    def get_cost_summary(self, user_id: str | None = None, since: float | None = None) -> dict:
        """Get cost summary for user/time range."""
        logs = self.get_call_logs(user_id, since)
        total_cost = sum(entry["cost_usd"] for entry in logs)
        total_tokens = sum(entry["input_tokens"] + entry["output_tokens"] for entry in logs)
        return {
            "total_cost_usd": total_cost,
            "total_tokens": total_tokens,
            "call_count": len(logs),
        }


# Global instance
_model_gateway: ModelGateway | None = None


def get_model_gateway() -> ModelGateway:
    """Get or create ModelGateway singleton."""
    global _model_gateway
    if _model_gateway is None:
        _model_gateway = ModelGateway()
    return _model_gateway
