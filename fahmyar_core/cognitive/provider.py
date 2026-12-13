from __future__ import annotations

import json
from typing import Any, Iterator, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import ProviderConfig


class ProviderError(RuntimeError):
    """Sanitized provider failure; never includes request bodies or secrets."""


def _read_bounded(response: Any, limit: int) -> bytes:
    raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ProviderError("provider_response_too_large")
    return raw


class ChatProvider(Protocol):
    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]: ...
    def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Iterator[dict[str, Any]]: ...


class OpenAICompatibleProvider:
    """Stdlib-only adapter for HTTPS Chat Completions-compatible endpoints."""

    def __init__(self, config: ProviderConfig):
        ready, reason = config.readiness()
        if not ready:
            raise ProviderError(reason)
        self.config = config
        self.endpoint = config.base_url + "/chat/completions"

    def _payload(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        is_cloudflare_glm = (
            "api.cloudflare.com" in self.config.base_url.lower()
            and self.config.model == "@cf/zai-org/glm-4.7-flash"
        )

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
        }

        if is_cloudflare_glm:
            payload["max_completion_tokens"] = self.config.max_output_tokens
            payload["chat_template_kwargs"] = {
                "enable_thinking": bool(self.config.thinking_enabled)
            }
        else:
            payload["max_tokens"] = self.config.max_output_tokens
            if self.config.thinking_enabled:
                payload["thinking"] = {"type": "enabled"}
                payload["reasoning_effort"] = self.config.reasoning_effort
            else:
                payload["temperature"] = 0.2

        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        return payload

    def _request(self, payload: dict[str, Any], accept: str) -> Request:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return Request(
            self.endpoint,
            data=raw,
            headers={
                "Authorization": "Bearer " + self.config.api_key,
                "Content-Type": "application/json",
                "Accept": accept,
            },
            method="POST",
        )

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        request = self._request(self._payload(messages, tools), "application/json")
        try:
            with urlopen(request, timeout=self.config.timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise ProviderError("provider_http_error")
                result = json.loads(_read_bounded(response, 2_000_000).decode("utf-8"))
        except HTTPError as exc:
            raise ProviderError(f"provider_http_error_{exc.code}") from None
        except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderError("provider_unavailable_or_invalid_response") from None
        except OSError:
            raise ProviderError("provider_network_error") from None
        if not isinstance(result, dict):
            raise ProviderError("provider_response_shape_invalid")
        choices = result.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderError("provider_choices_missing")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ProviderError("provider_message_missing")
        return message

    def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        """Stream user-visible text while privately assembling reasoning/tool deltas."""
        payload = self._payload(messages, tools)
        payload["stream"] = True
        request = self._request(payload, "text/event-stream")
        content_parts: list[str] = []
        tool_parts: dict[int, dict[str, Any]] = {}
        bytes_seen = 0
        try:
            with urlopen(request, timeout=self.config.timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise ProviderError("provider_http_error")
                content_type = response.headers.get("Content-Type", "")
                if "text/event-stream" not in content_type.lower():
                    result = json.loads(_read_bounded(response, 2_000_000).decode("utf-8"))
                    choices = result.get("choices") if isinstance(result, dict) else None
                    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                        raise ProviderError("provider_choices_missing")
                    message = choices[0].get("message")
                    if not isinstance(message, dict):
                        raise ProviderError("provider_message_missing")
                    yield {"type": "message", "message": message}
                    return
                for raw_line in response:
                    bytes_seen += len(raw_line)
                    if len(raw_line) > 256_000 or bytes_seen > 3_000_000:
                        raise ProviderError("provider_stream_too_large")
                    try:
                        line = raw_line.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        raise ProviderError("provider_stream_invalid_encoding") from None
                    if not line or line.startswith(":") or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        raise ProviderError("provider_stream_invalid_event") from None
                    if isinstance(chunk, dict) and chunk.get("error"):
                        raise ProviderError("provider_stream_error")
                    choices = chunk.get("choices") if isinstance(chunk, dict) else None
                    if not isinstance(choices, list) or not choices:
                        continue
                    choice = choices[0] if isinstance(choices[0], dict) else {}
                    delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
                    piece = delta.get("content")
                    if isinstance(piece, str) and piece:
                        content_parts.append(piece)
                        yield {"type": "delta", "text": piece}
                    tool_deltas = delta.get("tool_calls")
                    if isinstance(tool_deltas, list):
                        for tool_delta in tool_deltas:
                            if not isinstance(tool_delta, dict):
                                continue
                            try:
                                index = int(tool_delta.get("index", 0))
                            except (TypeError, ValueError):
                                continue
                            item = tool_parts.setdefault(index, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                            if isinstance(tool_delta.get("id"), str):
                                item["id"] = tool_delta["id"]
                            if isinstance(tool_delta.get("type"), str):
                                item["type"] = tool_delta["type"]
                            function_delta = tool_delta.get("function") if isinstance(tool_delta.get("function"), dict) else {}
                            if isinstance(function_delta.get("name"), str):
                                item["function"]["name"] += function_delta["name"]
                            if isinstance(function_delta.get("arguments"), str):
                                item["function"]["arguments"] += function_delta["arguments"]
        except HTTPError as exc:
            raise ProviderError(f"provider_http_error_{exc.code}") from None
        except ProviderError:
            raise
        except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderError("provider_unavailable_or_invalid_stream") from None
        except OSError:
            raise ProviderError("provider_network_error") from None

        assembled_tools = [tool_parts[index] for index in sorted(tool_parts)]
        final_message = {
            "content": "".join(content_parts),
            "tool_calls": assembled_tools,
        }
        yield {"type": "message", "message": final_message}
