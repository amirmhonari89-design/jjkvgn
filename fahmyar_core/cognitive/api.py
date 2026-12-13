from __future__ import annotations

import base64
import binascii
import json
from typing import Any, Iterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agent import CognitiveAgent
from .multimodal import (
    MAX_IMAGES, MAX_TEXT_FILES, MAX_TOTAL_IMAGE_BYTES,
    MAX_TOTAL_TEXT_FILE_CHARS, MAX_IMAGE_BYTES, MAX_TEXT_FILE_CHARS,
    validate_image_attachment, validate_text_attachment,
)


class ImageAttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=128)
    mime_type: str = Field(min_length=1, max_length=40)
    data_base64: str = Field(min_length=1, max_length=4_200_000)

    @model_validator(mode="after")
    def validate_content(self):
        validated = validate_image_attachment(self.model_dump())
        self.filename = str(validated["filename"])
        self.mime_type = str(validated["mime_type"])
        self.data_base64 = str(validated["data_base64"])
        return self


class TextAttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=128)
    text: str = Field(max_length=MAX_TEXT_FILE_CHARS)

    @model_validator(mode="after")
    def validate_content(self):
        validated = validate_text_attachment(self.model_dump())
        self.filename = str(validated["filename"])
        return self


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=6000)
    session_id: str | None = Field(default=None, max_length=80)
    images: list[ImageAttachmentInput] = Field(default_factory=list, max_length=MAX_IMAGES)
    text_files: list[TextAttachmentInput] = Field(default_factory=list, max_length=MAX_TEXT_FILES)
    # This flag is set only after the client shows the destination/data disclosure
    # and the user explicitly approves this individual turn.
    external_consent: bool = False

    @model_validator(mode="after")
    def validate_aggregate_bounds(self):
        image_bytes = 0
        for item in self.images:
            raw = base64.b64decode(item.data_base64, validate=True)
            image_bytes += len(raw)
            if len(raw) > MAX_IMAGE_BYTES:
                raise ValueError("image_size_out_of_bounds")
        if image_bytes > MAX_TOTAL_IMAGE_BYTES:
            raise ValueError("total_image_size_out_of_bounds")
        text_chars = sum(len(item.text) for item in self.text_files)
        if text_chars > MAX_TOTAL_TEXT_FILE_CHARS:
            raise ValueError("total_text_attachment_size_out_of_bounds")
        return self


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(min_length=8, max_length=80)


def _sse_events(events: Iterator[dict[str, Any]]) -> Iterator[str]:
    try:
        for event in events:
            yield "data: " + json.dumps(event, ensure_ascii=False, separators=(",", ":"), default=str) + "\n\n"
        yield "data: [DONE]\n\n"
    finally:
        close = getattr(events, "close", None)
        if callable(close):
            close()


class _ClosingStreamingResponse(StreamingResponse):
    """Close the original synchronous iterator on completion, disconnect or cancellation."""

    def __init__(self, content: Iterator[str], **kwargs: Any):
        self._source_iterator = iter(content)
        super().__init__(self._source_iterator, **kwargs)

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            close = getattr(self._source_iterator, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception("Failed to close cognitive streaming iterator")


def _provider_config(agent: CognitiveAgent):
    return getattr(agent.provider, "config", None) if agent.provider is not None else None


def _provider_ready_for_images(agent: CognitiveAgent) -> bool:
    config = _provider_config(agent)
    return bool(config and getattr(config, "vision_enabled", False))


def build_router(agent: CognitiveAgent, prefix: str = "/api/cognitive") -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["cognitive-core"])

    @router.get("/status")
    def status() -> dict[str, Any]:
        math_tool = agent.tools.get("math_solve")
        operation_count = len(math_tool.parameters.get("properties", {}).get("operation", {}).get("enum", [])) if math_tool else 0
        config = _provider_config(agent)
        return {
            "status": "configured" if agent.provider is not None else "provider_disabled",
            "provider_configured": agent.provider is not None,
            "provider_status": agent.provider_status,
            "provider_name": getattr(config, "display_name", None),
            "provider_destination": getattr(config, "base_url", None),
            "provider_model": getattr(config, "model", None),
            "local_tools": sorted(agent.tools),
            "math_operation_count": operation_count,
            "memory": "volatile_session_only",
            "persistent_storage": False,
            "streaming": callable(getattr(agent.provider, "stream", None)) if agent.provider is not None else False,
            "thinking_enabled": bool(getattr(config, "thinking_enabled", False)),
            "reasoning_effort": getattr(config, "reasoning_effort", None),
            "image_input_enabled": _provider_ready_for_images(agent),
            "text_file_input_enabled": agent.provider is not None,
            "pdf_input_enabled": False,
            "audio_input_enabled": False,
            "video_input_enabled": False,
            "per_turn_consent_required": agent.provider is not None,
            "multimodal_version": "1.0.0-alpha1",
        }

    @router.post("/turn")
    def turn(payload: TurnRequest, request: Request) -> dict[str, Any]:
        if payload.images and not _provider_ready_for_images(agent):
            raise HTTPException(status_code=422, detail={"status": "unsupported_input", "message": "ورودی تصویر برای ارائه‌دهندهٔ فعال در دسترس نیست."})
        if agent.provider is not None and not payload.external_consent:
            raise HTTPException(status_code=403, detail={"status": "consent_required", "message": "برای ارسال این پیام به ارائه‌دهندهٔ بیرونی، تأیید صریح همین نوبت لازم است."})
        principal_id = getattr(request.state, "principal_id", "local-dev")
        result = agent.turn(
            payload.message,
            payload.session_id,
            images=[item.model_dump() for item in payload.images],
            text_files=[item.model_dump() for item in payload.text_files],
            owner_id=principal_id,
        )
        if result.get("status") == "provider_error":
            raise HTTPException(status_code=503, detail=result)
        if result.get("status") == "invalid_input":
            raise HTTPException(status_code=422, detail=result)
        return result

    @router.post("/turn/stream")
    def turn_stream(payload: TurnRequest, request: Request) -> StreamingResponse:
        if payload.images and not _provider_ready_for_images(agent):
            events = iter([{"type": "error", "status": "unsupported_input", "message": "ورودی تصویر برای ارائه‌دهندهٔ فعال در دسترس نیست."}])
        elif agent.provider is not None and not payload.external_consent:
            events = iter([{"type": "error", "status": "consent_required", "message": "ارسال این پیام لغو شد؛ اجازهٔ ارسال به ارائه‌دهنده داده نشد."}])
        else:
            principal_id = getattr(request.state, "principal_id", "local-dev")
            events = agent.stream_turn(
                payload.message,
                payload.session_id,
                images=[item.model_dump() for item in payload.images],
                text_files=[item.model_dump() for item in payload.text_files],
                owner_id=principal_id,
            )
        return _ClosingStreamingResponse(
            _sse_events(events),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/reset")
    def reset(payload: ResetRequest, request: Request) -> dict[str, Any]:
        principal_id = getattr(request.state, "principal_id", "local-dev")
        return {"reset": agent.reset(payload.session_id, owner_id=principal_id)}

    return router
