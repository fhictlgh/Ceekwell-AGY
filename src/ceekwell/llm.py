"""Portkey-routed LangChain ChatOpenAI factory, structured output wrapper, and startup self-test."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any, Literal, Protocol, TypeVar

import httpx
import openai
from langchain_openai import ChatOpenAI
from portkey_ai import PORTKEY_GATEWAY_URL, createHeaders
from pydantic import BaseModel
from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential

from ceekwell.budget import DailyBudget
from ceekwell.config import Settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
StructuredMethod = Literal["json_schema", "function_calling"]


class BudgetExhaustedError(RuntimeError):
    """Raised when the global daily LLM call cap has been reached."""


class LLMCallError(RuntimeError):
    """Raised when an LLM call fails after configured retries."""


class _HealthCheckResponse(BaseModel):
    ok: bool


@dataclass(frozen=True)
class SelfTestResult:
    ok: bool
    error: str | None = None
    structured_method: StructuredMethod = "json_schema"


class LLMClient(Protocol):
    @property
    def model_name(self) -> str:
        ...

    def invoke_structured(
        self,
        schema: type[T],
        messages: list[Any],
        *,
        budget: DailyBudget | None = None,
    ) -> T:
        ...


def _is_transient_error(exc: BaseException) -> bool:
    if isinstance(
        exc,
        (
            TimeoutError,
            ConnectionError,
            httpx.TimeoutException,
            httpx.ConnectError,
            openai.APITimeoutError,
            openai.RateLimitError,
            openai.InternalServerError,
            openai.APIConnectionError,
        ),
    ):
        return True
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int) and (status_code == 429 or status_code >= 500):
        return True
    return False


class PortkeyLLMFactory:
    """Creates Portkey-routed ChatOpenAI instances without temperature and handles structured calls."""

    def __init__(
        self,
        settings: Settings,
        *,
        chat_model_override: Any | None = None,
        retry_wait_s: float = 1.0,
    ) -> None:
        self._settings = settings
        self._chat_model_override = chat_model_override
        self._chat_model: Any | None = chat_model_override
        self._structured_method: StructuredMethod = "json_schema"
        self._retry_wait_s = retry_wait_s

    @property
    def model_name(self) -> str:
        return self._settings.llm_model

    @property
    def structured_method(self) -> StructuredMethod:
        return self._structured_method

    def build_headers(self) -> dict[str, str]:
        kwargs: dict[str, Any] = {"api_key": self._settings.portkey_api_key}
        if self._settings.portkey_virtual_key:
            kwargs["virtual_key"] = self._settings.portkey_virtual_key
        elif self._settings.portkey_config_id:
            kwargs["config"] = self._settings.portkey_config_id
        elif self._settings.portkey_provider:
            kwargs["provider"] = self._settings.portkey_provider
        return dict(createHeaders(**kwargs))

    def _resolve_api_key(self) -> str:
        if self._settings.portkey_virtual_key or self._settings.portkey_config_id:
            return "X"
        if self._settings.portkey_provider and self._settings.provider_api_key:
            return self._settings.provider_api_key
        # Explicitly pass Portkey API key so ChatOpenAI never falls back to OPENAI_API_KEY in env.
        return self._settings.portkey_api_key or "X"

    def build_chat_model(self) -> Any:
        if self._chat_model_override is not None:
            return self._chat_model_override
        headers = self.build_headers()
        base_url = self._settings.portkey_base_url or PORTKEY_GATEWAY_URL
        # IMPORTANT: Do NOT pass temperature or any other sampling parameter.
        return ChatOpenAI(
            api_key=self._resolve_api_key(),
            base_url=base_url,
            default_headers=headers,
            model=self._settings.llm_model,
            timeout=self._settings.llm_timeout_s,
            max_retries=0,
        )

    def _get_chat_model(self) -> Any:
        if self._chat_model is None:
            self._chat_model = self.build_chat_model()
        return self._chat_model

    def run_startup_self_test(self) -> SelfTestResult:
        """Run one tiny structured call at startup without touching the daily budget."""
        if self._chat_model_override is None and not self._settings.portkey_api_key:
            msg = "PORTKEY_API_KEY is not set."
            logger.error("LLM startup self-test failed: %s", msg)
            return SelfTestResult(ok=False, error=msg)

        chat = self._get_chat_model()
        prompt = [
            ("system", "Respond with JSON setting ok to true."),
            ("human", "Health check."),
        ]

        try:
            runnable = chat.with_structured_output(_HealthCheckResponse, method="json_schema")
            res = runnable.invoke(prompt)
            if isinstance(res, _HealthCheckResponse) and res.ok:
                self._structured_method = "json_schema"
                return SelfTestResult(ok=True, structured_method="json_schema")
        except Exception as first_exc:
            logger.warning(
                "Structured output method='json_schema' failed (%s); falling back to 'function_calling'.",
                type(first_exc).__name__,
            )
            try:
                runnable = chat.with_structured_output(
                    _HealthCheckResponse, method="function_calling"
                )
                res = runnable.invoke(prompt)
                if isinstance(res, _HealthCheckResponse) and res.ok:
                    self._structured_method = "function_calling"
                    return SelfTestResult(ok=True, structured_method="function_calling")
                err = "Self-test returned unexpected response."
                logger.error("LLM startup self-test failed: %s", err)
                return SelfTestResult(ok=False, error=err)
            except Exception as second_exc:
                err = f"{type(second_exc).__name__}: {second_exc}"
                logger.error("LLM startup self-test failed: %s", err)
                return SelfTestResult(ok=False, error=err)

        err = "Self-test returned ok=False."
        logger.error("LLM startup self-test failed: %s", err)
        return SelfTestResult(ok=False, error=err)

    def invoke_structured(
        self,
        schema: type[T],
        messages: list[Any],
        *,
        budget: DailyBudget | None = None,
    ) -> T:
        """Invoke structured output with up to 2 transient retries; every attempt consumes budget."""
        chat = self._get_chat_model()
        runnable = chat.with_structured_output(schema, method=self._structured_method)

        def _single_attempt() -> T:
            if budget is not None and not budget.try_consume():
                raise BudgetExhaustedError("Daily LLM call budget exhausted.")
            result = runnable.invoke(messages)
            if isinstance(result, schema):
                return result
            return schema.model_validate(result)

        wait_strategy = (
            wait_exponential(multiplier=self._retry_wait_s, min=self._retry_wait_s, max=8)
            if self._retry_wait_s > 0
            else wait_exponential(multiplier=0, min=0, max=0)
        )

        retrying = Retrying(
            stop=stop_after_attempt(3),  # 1 initial + up to 2 retries
            wait=wait_strategy,
            retry=retry_if_exception(_is_transient_error),
            reraise=True,
        )

        try:
            return retrying(_single_attempt)
        except BudgetExhaustedError:
            raise
        except Exception as exc:
            raise LLMCallError(f"{type(exc).__name__}: {exc}") from exc
