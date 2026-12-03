from typing import Any

import pytest
from pydantic import BaseModel

from ceekwell.budget import DailyBudget
from ceekwell.config import Settings
from ceekwell.llm import BudgetExhaustedError, LLMCallError, PortkeyLLMFactory


class _TinySchema(BaseModel):
    ok: bool


def test_chat_model_never_passes_temperature_and_ignores_openai_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-be-ignored")
    captured: dict[str, Any] = {}

    class DummyChatOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("ceekwell.llm.ChatOpenAI", DummyChatOpenAI)

    settings = Settings(
        PORTKEY_API_KEY="pk-test-key",
        PORTKEY_VIRTUAL_KEY="vk-test",
        LLM_MODEL="gpt-6.1-sol",
    )
    factory = PortkeyLLMFactory(settings)
    factory.build_chat_model()

    assert "temperature" not in captured
    assert captured["model"] == "gpt-6.1-sol"
    assert captured["max_retries"] == 0
    assert captured["api_key"] == "X"
    assert captured["api_key"] != "sk-should-be-ignored"
    assert captured["default_headers"]["x-portkey-api-key"] == "pk-test-key"
    assert captured["default_headers"]["x-portkey-virtual-key"] == "vk-test"


def test_headers_support_config_provider_and_direct_portkey_key(monkeypatch):
    captured: list[dict[str, Any]] = []

    class DummyChatOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            captured.append(kwargs)

    monkeypatch.setattr("ceekwell.llm.ChatOpenAI", DummyChatOpenAI)

    # Config ID
    PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-1", PORTKEY_CONFIG_ID="pc-abc")
    ).build_chat_model()
    assert captured[-1]["default_headers"]["x-portkey-config"] == "pc-abc"
    assert captured[-1]["api_key"] == "X"

    # Explicit provider + provider key
    PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-2", PORTKEY_PROVIDER="openai", PROVIDER_API_KEY="prov-key")
    ).build_chat_model()
    assert captured[-1]["default_headers"]["x-portkey-provider"] == "openai"
    assert captured[-1]["api_key"] == "prov-key"

    # Portkey API key only (Model Catalog / workspace routing)
    PortkeyLLMFactory(Settings(PORTKEY_API_KEY="pk-3")).build_chat_model()
    assert captured[-1]["default_headers"]["x-portkey-api-key"] == "pk-3"
    assert captured[-1]["api_key"] == "pk-3"


def test_startup_self_test_falls_back_to_function_calling():
    class FallbackFakeChat:
        def with_structured_output(self, schema: type[BaseModel], *, method: str):
            class _Runnable:
                def invoke(self, _messages: Any) -> Any:
                    if method == "json_schema":
                        raise ValueError("json_schema not supported")
                    return schema(ok=True)

            return _Runnable()

    factory = PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-test"),
        chat_model_override=FallbackFakeChat(),
    )
    result = factory.run_startup_self_test()
    assert result.ok is True
    assert result.structured_method == "function_calling"


def test_startup_self_test_failure_does_not_raise_or_consume_budget():
    class FailingFakeChat:
        def with_structured_output(self, schema: type[BaseModel], *, method: str):
            class _Runnable:
                def invoke(self, _messages: Any) -> Any:
                    raise RuntimeError("gateway unreachable")

            return _Runnable()

    budget = DailyBudget(cap=10)
    factory = PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-test"),
        chat_model_override=FailingFakeChat(),
    )
    result = factory.run_startup_self_test()
    assert result.ok is False
    assert result.error
    assert budget.count() == 0


def test_transient_error_retries_twice_and_consumes_budget_each_attempt():
    attempts = {"n": 0}

    class FlakyFakeChat:
        def with_structured_output(self, schema: type[BaseModel], *, method: str):
            class _Runnable:
                def invoke(self, _messages: Any) -> Any:
                    attempts["n"] += 1
                    if attempts["n"] < 3:
                        raise TimeoutError("transient timeout")
                    return schema(ok=True)

            return _Runnable()

    budget = DailyBudget(cap=10)
    factory = PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-test"),
        chat_model_override=FlakyFakeChat(),
        retry_wait_s=0.0,
    )
    res = factory.invoke_structured(_TinySchema, [("human", "ping")], budget=budget)
    assert res.ok is True
    assert attempts["n"] == 3
    assert budget.count() == 3


def test_budget_exhausted_blocks_call():
    called = {"n": 0}

    class CountingFakeChat:
        def with_structured_output(self, schema: type[BaseModel], *, method: str):
            class _Runnable:
                def invoke(self, _messages: Any) -> Any:
                    called["n"] += 1
                    return schema(ok=True)

            return _Runnable()

    budget = DailyBudget(cap=0)
    factory = PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-test"),
        chat_model_override=CountingFakeChat(),
    )
    with pytest.raises(BudgetExhaustedError):
        factory.invoke_structured(_TinySchema, [("human", "ping")], budget=budget)
    assert called["n"] == 0


def test_exhausted_retries_raises_llm_call_error():
    class AlwaysTimeoutChat:
        def with_structured_output(self, schema: type[BaseModel], *, method: str):
            class _Runnable:
                def invoke(self, _messages: Any) -> Any:
                    raise TimeoutError("still down")

            return _Runnable()

    budget = DailyBudget(cap=10)
    factory = PortkeyLLMFactory(
        Settings(PORTKEY_API_KEY="pk-test"),
        chat_model_override=AlwaysTimeoutChat(),
        retry_wait_s=0.0,
    )
    with pytest.raises(LLMCallError):
        factory.invoke_structured(_TinySchema, [("human", "ping")], budget=budget)
    assert budget.count() == 3
