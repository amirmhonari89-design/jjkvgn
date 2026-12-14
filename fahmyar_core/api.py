"""HTTP adapter. The browser is a thin client; all reasoning stays server-side."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal
import base64
import hashlib
import hmac
import os
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator
from jsonschema import Draft202012Validator
import json

from . import __version__
from .engine import analyze, SCOPE_VERSION
from .math_workbench import ENGINE_VERSION as MATH_ENGINE_VERSION, supported_math_operations
from .math_isolation import (
    MathIsolationBusy, MathIsolationError, MathIsolationInputError, MathIsolationTimeout,
    execute_isolated_math_request, public_execution_controls,
)
from .validator import validate_runtime_output
from .learning import (
    LearningInputError, check_answer as check_practice_answer,
    generate_practice, get_hint, list_skills,
)
from .ops import operational_preflight
from .planner import IR_VERSION, PLANNER_VERSION, plan_math_request, plan_typed_ir_v2_operation_request
from .conversation import (ProposalError, chat_capabilities, propose_chat_turn, execute_chat_proposal)

MAX_REQUEST_BODY_BYTES = 32768
MAX_MULTIMODAL_REQUEST_BODY_BYTES = 12 * 1024 * 1024


def request_body_limit(path: str) -> int:
    if path in {"/api/cognitive/turn", "/api/cognitive/turn/stream"}:
        return MAX_MULTIMODAL_REQUEST_BODY_BYTES
    return MAX_REQUEST_BODY_BYTES
PACKAGE_ROOT = Path(__file__).resolve().parent
ASSET_ROOT = PACKAGE_ROOT / "assets"
RUNTIME_SCHEMA = json.loads((ASSET_ROOT / "schemas" / "runtime_output_v1.json").read_text(encoding="utf-8"))
RUNTIME_SCHEMA_VALIDATOR = Draft202012Validator(RUNTIME_SCHEMA)
MATH_SCHEMA = json.loads((ASSET_ROOT / "schemas" / "math_workbench_output_v1.json").read_text(encoding="utf-8"))
MATH_SCHEMA_VALIDATOR = Draft202012Validator(MATH_SCHEMA)


class MaxRequestBodyMiddleware:
    """Enforce the request-byte cap even when Content-Length is absent."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_REQUEST_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        # Authenticate before buffering any request body. This prevents an
        # unauthenticated client from consuming the full multimodal body cap.
        access_request = Request(scope, receive)
        access_response = _access_control_response(access_request)
        if access_response is not None:
            _apply_security_headers(access_response, scope.get("path", ""), request_id)
            await access_response(scope, receive, send)
            return

        limit = request_body_limit(scope.get("path", ""))
        buffered = []
        total = 0
        disconnected = False
        while True:
            message = await receive()
            if message.get("type") == "http.disconnect":
                buffered.append(message)
                disconnected = True
                break
            if message.get("type") != "http.request":
                continue
            body = message.get("body", b"")
            total += len(body)
            if total > limit:
                response = JSONResponse({"detail": "درخواست بیش از اندازهٔ مجاز است."}, status_code=413)
                # This middleware is outside FastAPI's HTTP middleware stack.
                # Apply the same headers here so chunked requests without a
                # Content-Length header cannot bypass cache/security controls.
                _apply_security_headers(response, scope.get("path", ""), request_id)
                await response(scope, receive, send)
                return
            buffered.append(message)
            if not message.get("more_body", False):
                break

        async def replay_receive():
            if buffered:
                return buffered.pop(0)
            if disconnected:
                return {"type": "http.disconnect"}
            return await receive()

        await self.app(scope, replay_receive, send)

app = FastAPI(
    title="فهم‌یار — میزکار ریاضی چندشاخه",
    version=__version__,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(MaxRequestBodyMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)


@app.exception_handler(RequestValidationError)
async def safe_request_validation_error(request: Request, exc: RequestValidationError):
    """Do not reflect submitted values in validation errors or logs."""
    response = JSONResponse(
        {"detail": "ساختار یا اندازهٔ درخواست معتبر نیست."},
        status_code=422,
    )
    return _apply_security_headers(response, request.url.path, getattr(request.state, "request_id", None))


def _set_request_principal(request: Request, principal_id: str) -> None:
    request.scope.setdefault("state", {})["principal_id"] = principal_id


def _access_control_response(request: Request) -> JSONResponse | None:
    """Basic Auth gate with optional per-user SHA-256 token map; local mode uses one local principal."""
    if request.url.path == "/api/health":
        _set_request_principal(request, "health-probe")
        return None

    username = os.environ.get("FAHMYAR_ACCESS_USERNAME", "")
    password = os.environ.get("FAHMYAR_ACCESS_PASSWORD", "")
    token_map_raw = os.environ.get("FAHMYAR_USER_TOKENS_JSON", "").strip()
    require_auth = os.environ.get("FAHMYAR_REQUIRE_ACCESS_AUTH", "").strip().lower() in {"1", "true", "yes", "on"}
    legacy_any = bool(username or password)
    any_credential = legacy_any or bool(token_map_raw)

    if not require_auth and not any_credential:
        _set_request_principal(request, "local-dev")
        return None

    user_tokens = None
    if token_map_raw:
        if legacy_any or len(token_map_raw) > 65536:
            response = JSONResponse({"detail": "کنترل دسترسی سرویس پیکربندی نشده است."}, status_code=503)
            response.headers["Cache-Control"] = "no-store, max-age=0"
            return response
        try:
            parsed = json.loads(token_map_raw)
            if not isinstance(parsed, dict) or not (1 <= len(parsed) <= 256):
                raise ValueError("invalid_user_token_map")
            user_tokens = {}
            for principal, digest in parsed.items():
                if (not isinstance(principal, str) or not (3 <= len(principal) <= 64)
                        or any(not (ch.isalnum() or ch in "_-.") for ch in principal)
                        or not isinstance(digest, str) or len(digest) != 64
                        or any(ch not in "0123456789abcdefABCDEF" for ch in digest)):
                    raise ValueError("invalid_user_token_entry")
                user_tokens[principal] = digest.lower()
        except (ValueError, TypeError, json.JSONDecodeError):
            response = JSONResponse({"detail": "کنترل دسترسی سرویس پیکربندی نشده است."}, status_code=503)
            response.headers["Cache-Control"] = "no-store, max-age=0"
            return response
    elif not username or not password or ":" in username:
        response = JSONResponse({"detail": "کنترل دسترسی سرویس پیکربندی نشده است."}, status_code=503)
        response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

    header = request.headers.get("authorization", "")
    scheme, separator, token = header.partition(" ")
    if not separator or scheme.lower() != "basic" or not token.strip():
        return _basic_auth_required()
    try:
        decoded = base64.b64decode(token.strip(), validate=True).decode("utf-8")
        supplied_user, colon, supplied_password = decoded.partition(":")
    except (ValueError, UnicodeDecodeError):
        return _basic_auth_required()
    if not colon or not supplied_user or len(supplied_password) > 512:
        return _basic_auth_required()

    if user_tokens is not None:
        expected_digest = user_tokens.get(supplied_user)
        supplied_digest = hashlib.sha256(supplied_password.encode("utf-8")).hexdigest()
        if expected_digest is None or not hmac.compare_digest(supplied_digest, expected_digest):
            return _basic_auth_required()
        principal_id = supplied_user
    else:
        user_ok = hmac.compare_digest(supplied_user.encode("utf-8"), username.encode("utf-8"))
        password_ok = hmac.compare_digest(supplied_password.encode("utf-8"), password.encode("utf-8"))
        if not (user_ok and password_ok):
            return _basic_auth_required()
        # Legacy single-account mode is one principal, not a multi-user identity system.
        principal_id = "legacy-" + username

    _set_request_principal(request, principal_id)
    return None


def _basic_auth_required() -> JSONResponse:
    response = JSONResponse({"detail": "برای دسترسی به این سرویس احراز هویت لازم است."}, status_code=401)
    response.headers["WWW-Authenticate"] = 'Basic realm="Fahmyar", charset="UTF-8"'
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


def _apply_security_headers(response, path: str, request_id: str | None = None):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if request_id:
        response.headers["X-Request-ID"] = request_id
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; font-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


@app.middleware("http")
async def security_and_cache_headers(request: Request, call_next):
    """Set restrictive same-origin defaults; no request payload is logged here."""
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > request_body_limit(request.url.path):
        response = JSONResponse({"detail": "درخواست بیش از اندازهٔ مجاز است."}, status_code=413)
        return _apply_security_headers(response, request.url.path, getattr(request.state, "request_id", None))

    response = await call_next(request)
    request_id = getattr(request.state, "request_id", None)
    return _apply_security_headers(response, request.url.path, request_id)


class StepInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expression: str = Field(max_length=500)
    line_role: Literal["equation", "arithmetic_check", "substitution_check", "answer_statement", "unknown"] = "unknown"

class MathSolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(min_length=1, max_length=80)
    data: dict[str, Any]


class MathPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(min_length=1, max_length=80)
    data: dict[str, Any]


class IRV2MathRequest(BaseModel):
    """Typed Math IR v2 operation request; raw source text is never accepted."""
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(min_length=1, max_length=80)
    ir: dict[str, Any]
    field_bindings: dict[str, Any]
    constants: dict[str, Any] = Field(default_factory=dict)
    source_lengths: dict[str, StrictInt] = Field(default_factory=dict)
    confirmed: StrictBool = False


class MathDAGRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ir: dict[str, Any]
    nodes: list[dict[str, Any]] = Field(min_length=1, max_length=8)
    source_lengths: dict[str, StrictInt] = Field(default_factory=dict)
    request_id: str = Field(pattern=r"^[A-Fa-f0-9-]{8,64}$")
    confirmed: StrictBool = False
    plan_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class MathDAGCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[A-Fa-f0-9-]{8,64}$")


class PracticeGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill_id: str = Field(min_length=1, max_length=40)
    seed: int = Field(ge=0, le=4294967295, strict=True)
    count: int = Field(default=1, ge=1, le=5, strict=True)


class PracticeHintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=1, max_length=80)
    hint_index: int = Field(ge=0, le=2, strict=True)


class PracticeCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=120)


class InterpretFaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=500)


class ChatProposeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=500)


class ChatExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposal_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    operation: str = Field(min_length=1, max_length=80)
    data: dict[str, Any]
    ir: dict[str, Any]
    confirmed: bool


class ChatExecuteIRV2Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposal_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    operation: str = Field(min_length=1, max_length=80)
    ir: dict[str, Any]
    field_bindings: dict[str, Any]
    constants: dict[str, Any] = Field(default_factory=dict)
    source_lengths: dict[str, StrictInt] = Field(default_factory=dict)
    confirmed: StrictBool


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equation: str | None = Field(default=None, max_length=500)
    steps: list[StepInput] = Field(default_factory=list, max_length=30)
    input_mode: Literal["typed", "ocr_confirmed", "ocr_unconfirmed"] = "typed"

    @field_validator("equation")
    @classmethod
    def normalize_blank_equation(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None
        return value

@app.get("/api/math/operations")
def math_operations() -> dict:
    operations = supported_math_operations()
    phase_counts = {phase: sum(item["phase"] == phase for item in operations) for phase in "ABCDEF"}
    return {"engine_version": MATH_ENGINE_VERSION, "count": len(operations), "phase_counts": phase_counts, "operations": operations}


@app.get("/api/math/capabilities")
def math_capabilities() -> dict:
    """Publish the exact finite capability boundary; never imply universal mathematics."""
    operations = supported_math_operations()
    by_domain: dict[str, list[str]] = {}
    for item in operations:
        by_domain.setdefault(item["domain"], []).append(item["operation"])
    phase_counts = {phase: sum(item["phase"] == phase for item in operations) for phase in "ABCDEF"}
    return {
        "product_version": __version__,
        "engine_version": MATH_ENGINE_VERSION,
        "operation_count": len(operations),
        "phase_counts": phase_counts,
        "planner_version": PLANNER_VERSION,
        "math_ir_preview_version": IR_VERSION,
        "domains": {domain: sorted(names) for domain, names in sorted(by_domain.items())},
        "solver_mode": "closed_deterministic_registry",
        "math_execution_isolation": "one_shot_resource_bounded_process",
        "math_worker_slots_per_process": 2,
        "math_worker_cpu_limit_seconds": 8,
        "math_worker_memory_limit_mib": 768,
        "math_worker_wall_timeout_seconds": 12,
        "math_worker_overload_policy": "reject_without_queue",
        "chat_pipeline_version": "0.2.0",
        "chat_provider": "none",
        "expression_parser": "bounded_allowlist_ast",
        "universal_math_claim": False,
        "unsupported_is_explicit": True,
        "learning_mode": "stateless_synthetic_practice",
        "learning_skill_count": len(list_skills()["skills"]),
    }


@app.get("/api/ops/preflight")
def ops_preflight() -> dict:
    """Report local operational facts without pretending to attest a host."""
    operations = supported_math_operations()
    return operational_preflight(
        operation_count=len(operations),
        max_request_bytes=MAX_REQUEST_BODY_BYTES,
        docs_enabled=app.docs_url is not None or app.redoc_url is not None,
        openapi_enabled=app.openapi_url is not None,
        persistence_configured=False,
    )


@app.get("/api/learning/skills")
def learning_skills() -> dict:
    return list_skills()


@app.post("/api/learning/practice")
def learning_practice(payload: PracticeGenerateRequest) -> dict:
    try:
        return generate_practice(payload.skill_id, payload.seed, payload.count)
    except LearningInputError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc


@app.post("/api/learning/hint")
def learning_hint(payload: PracticeHintRequest) -> dict:
    try:
        return get_hint(payload.challenge_id, payload.hint_index)
    except LearningInputError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc


@app.post("/api/learning/check")
def learning_check(payload: PracticeCheckRequest) -> dict:
    try:
        return check_practice_answer(payload.challenge_id, payload.answer)
    except LearningInputError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc


@app.get("/api/health")
def health() -> dict:
    operations = supported_math_operations()
    phase_counts = {phase: sum(item["phase"] == phase for item in operations) for phase in "ABCDEF"}
    return {
        "status": "ok",
        "product_version": __version__,
        "scope_version": SCOPE_VERSION,
        "runtime_mode": "server_only",
        "persistence": "disabled",
        "math_engine_version": MATH_ENGINE_VERSION,
        "math_operation_count": len(operations),
        "math_phase_counts": phase_counts,
        "math_planner_version": PLANNER_VERSION,
        "math_ir_preview_version": IR_VERSION,
        "learning_skill_count": len(list_skills()["skills"]),
        "learning_persistence": "disabled",
        "solver_mode": "closed_deterministic_registry",
        "math_execution_isolation": "one_shot_resource_bounded_process",
        "math_worker_slots_per_process": 2,
        "math_worker_cpu_limit_seconds": 8,
        "math_worker_memory_limit_mib": 768,
        "math_worker_wall_timeout_seconds": 12,
        "math_worker_overload_policy": "reject_without_queue",
        "chat_pipeline_version": "0.2.0",
        "chat_provider": "none",
    }

@app.post("/api/analyze")
def analyze_route(payload: AnalyzeRequest) -> dict:
    try:
        steps = [{"expression": s.expression, "line_role": s.line_role} for s in payload.steps]
        output = analyze(payload.equation, steps, input_mode=payload.input_mode)
        schema_errors = list(RUNTIME_SCHEMA_VALIDATOR.iter_errors(output))
        semantic_issues = validate_runtime_output(output, payload.equation, steps, payload.input_mode)
        if schema_errors or semantic_issues:
            # Fail closed. Internal details and student input are never echoed.
            raise RuntimeError("runtime contract violation")
        return output
    except Exception as exc:  # Fail closed without logging or echoing private student work.
        raise HTTPException(status_code=422, detail="ورودی قابل‌تحلیل نیست؛ متن را بررسی یا دامنهٔ پشتیبانی را ببینید.") from exc

@app.get("/")
def home():
    return FileResponse(ASSET_ROOT / "web" / "index.html")

app.mount("/static", StaticFiles(directory=ASSET_ROOT / "web"), name="static")
@app.post("/api/math/interpret-fa")
def interpret_fa_route(payload: InterpretFaRequest) -> dict:
    """Return a deterministic proposal only; never execute the proposed math operation."""
    from .phase_f import interpret_fa_text
    return interpret_fa_text(payload.text)


@app.post("/api/math/interpret-fa-v2")
def interpret_fa_v2_route(payload: InterpretFaRequest) -> dict:
    """Parse a Persian word problem into a bounded IR v2 candidate; never execute it."""
    from .persian_word_problems import parse_persian_word_problem
    candidate = parse_persian_word_problem(payload.text)
    # Do not echo the original prompt or include a copy in diagnostics.
    return candidate


@app.post("/api/math/plan")
def plan_math_route(payload: MathPlanRequest) -> dict:
    """Preview a redacted typed-IR/solver plan without executing or persisting math."""
    return plan_math_request(payload.model_dump())


@app.post("/api/math/solve")
def solve_math_route(payload: MathSolveRequest) -> dict:
    """Solve and verify in a bounded worker process; never run untrusted math in the API process."""
    try:
        output, verification, execution_controls = execute_isolated_math_request(payload.model_dump())
    except MathIsolationBusy as exc:
        raise HTTPException(status_code=503, detail="ظرفیت هم‌زمان موتور ریاضی تکمیل است؛ کمی بعد درخواست را تکرار کنید.") from exc
    except MathIsolationTimeout as exc:
        raise HTTPException(status_code=504, detail="محاسبه از سقف زمان مجاز عبور کرد؛ نتیجه‌ای منتشر نشد.") from exc
    except MathIsolationInputError as exc:
        raise HTTPException(status_code=413, detail="اندازه یا ساختار درخواست ریاضی مجاز نیست.") from exc
    except MathIsolationError as exc:
        raise HTTPException(status_code=503, detail="پردازش ایزولهٔ موتور ریاضی در دسترس نیست؛ نتیجه‌ای منتشر نشد.") from exc

    from .math_result_policy import build_api_policy_fields
    output.update(build_api_policy_fields(output, verification))
    output["execution_isolation"] = public_execution_controls(execution_controls)
    schema_errors = list(MATH_SCHEMA_VALIDATOR.iter_errors(output))
    if schema_errors:
        # Do not expose validator details or submitted values.
        raise HTTPException(status_code=500, detail="خطای داخلی در قرارداد خروجی موتور ریاضی.")
    return output



@app.post("/api/math/plan-ir-v2")
def plan_math_ir_v2_route(payload: IRV2MathRequest) -> dict:
    """Adapt a structured IR v2 request and preview its legacy typed operation input."""
    from .typed_ir_v2 import typed_math_ir_v2_from_dict
    from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input

    try:
        ir = typed_math_ir_v2_from_dict(payload.ir, source_lengths=payload.source_lengths)
    except ValueError:
        raise HTTPException(status_code=422, detail="ساختار Typed Math IR v2 معتبر نیست.")
    adapted = adapt_ir_v2_to_operation_input(
        ir, payload.operation, payload.field_bindings, payload.constants, source_lengths=payload.source_lengths
    )
    if adapted.status != "ADAPTED" or adapted.data is None:
        return {
            "status": adapted.status.lower(),
            "operation": payload.operation,
            "adapter_errors": list(adapted.errors),
            "adapter_warnings": list(adapted.warnings),
            "execution_performed": False,
            "persistence": "disabled",
        }

    plan = plan_typed_ir_v2_operation_request(
        ir, payload.operation, payload.field_bindings, payload.constants, source_lengths=payload.source_lengths
    )
    if plan.get("status") != "planned":
        return {
            "status": "planner_rejected",
            "operation": payload.operation,
            "adapter_status": plan.get("semantic_adapter_status", "REJECTED"),
            "planner_code": plan.get("code", "planner_rejected"),
            "execution_performed": False,
            "persistence": "disabled",
        }
    return {
        "status": "planned",
        "operation": payload.operation,
        "input_contract": "typed_math_ir_v2",
        "adapter_status": adapted.status,
        "adapter_warnings": list(adapted.warnings),
        "unit_context": adapted.unit_context or {},
        "planner": plan,
        "execution_performed": False,
        "persistence": "disabled",
    }


@app.post("/api/math/solve-ir-v2")
def solve_math_ir_v2_route(payload: IRV2MathRequest) -> dict:
    """Execute only an explicitly confirmed IR v2 request through the isolated solver/verifier."""
    if payload.confirmed is not True:
        raise HTTPException(status_code=400, detail="برای اجرای محاسبه باید درخواست را صریحاً تأیید کنی.")

    from .typed_ir_v2 import typed_math_ir_v2_from_dict
    from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input
    try:
        ir = typed_math_ir_v2_from_dict(payload.ir, source_lengths=payload.source_lengths)
    except ValueError:
        raise HTTPException(status_code=422, detail="ساختار Typed Math IR v2 معتبر نیست.")

    adapted = adapt_ir_v2_to_operation_input(
        ir, payload.operation, payload.field_bindings, payload.constants, source_lengths=payload.source_lengths
    )
    if adapted.status != "ADAPTED" or adapted.data is None:
        raise HTTPException(status_code=422, detail="تبدیل معنایی IR v2 به ورودی عملیات موفق نبود.")

    plan = plan_typed_ir_v2_operation_request(
        ir, payload.operation, payload.field_bindings, payload.constants, source_lengths=payload.source_lengths
    )
    if plan.get("status") != "planned":
        raise HTTPException(status_code=422, detail="Planner ورودی معنایی را نپذیرفت؛ محاسبه انجام نشد.")

    try:
        output, verification, execution_controls = execute_isolated_math_request(
            {"operation": payload.operation, "data": adapted.data}
        )
    except MathIsolationBusy as exc:
        raise HTTPException(status_code=503, detail="ظرفیت هم‌زمان موتور ریاضی تکمیل است؛ درخواست اجرا نشد.") from exc
    except MathIsolationTimeout as exc:
        raise HTTPException(status_code=504, detail="محاسبه از سقف زمان مجاز عبور کرد؛ نتیجه‌ای منتشر نشد.") from exc
    except MathIsolationInputError as exc:
        raise HTTPException(status_code=413, detail="اندازه یا ساختار درخواست ریاضی مجاز نیست.") from exc
    except MathIsolationError as exc:
        raise HTTPException(status_code=503, detail="پردازش ایزولهٔ موتور ریاضی در دسترس نیست؛ نتیجه‌ای منتشر نشد.") from exc

    from .math_result_policy import build_api_policy_fields
    output.update(build_api_policy_fields(output, verification))
    output["execution_isolation"] = public_execution_controls(execution_controls)
    if list(MATH_SCHEMA_VALIDATOR.iter_errors(output)):
        raise HTTPException(status_code=500, detail="خطای داخلی در قرارداد خروجی موتور ریاضی.")
    return {
        "status": "executed",
        "operation": payload.operation,
        "input_contract": "typed_math_ir_v2",
        "adapter_status": adapted.status,
        "adapter_warnings": list(adapted.warnings),
        "unit_context": adapted.unit_context or {},
        "solver_output": output,
        "execution_performed": True,
        "persistence": "disabled",
    }


def _scoped_dag_request_id(request: Request, request_id: str) -> str:
    principal = str(request.scope.get("state", {}).get("principal_id", "unknown"))
    return hashlib.sha256(f"{principal}:{request_id}".encode("utf-8")).hexdigest()


@app.post("/api/math/plan-dag")
def plan_math_dag_route(payload: MathDAGRequest) -> dict:
    from .multi_operation import DAGValidationError, plan_operation_dag
    from .typed_ir_v2 import typed_math_ir_v2_from_dict

    try:
        ir = typed_math_ir_v2_from_dict(payload.ir, source_lengths=payload.source_lengths)
        plan = plan_operation_dag(ir, payload.nodes, source_lengths=payload.source_lengths)
    except ValueError as exc:
        code = getattr(exc, "code", "typed_ir_or_dag_invalid")
        raise HTTPException(status_code=422, detail=code) from exc
    return {
        "status": "planned",
        "planner": "fahmyar-operation-dag/1.0",
        "plan_fingerprint": plan.fingerprint,
        "execution_order": list(plan.order),
        "nodes": list(plan.nodes),
        "edges": list(plan.edges),
        "execution_performed": False,
        "persistence": "disabled",
        "provider": "none",
    }


@app.post("/api/math/solve-dag")
def solve_math_dag_route(payload: MathDAGRequest, request: Request) -> dict:
    from .multi_operation import DAGValidationError, execute_operation_dag
    from .typed_ir_v2 import typed_math_ir_v2_from_dict

    if payload.confirmed is not True:
        raise HTTPException(status_code=400, detail="برای اجرای DAG باید آن را صریحاً تأیید کنی.")
    if not payload.plan_fingerprint:
        raise HTTPException(status_code=400, detail="شناسهٔ یکپارچگی پیش‌نمایش Planner لازم است.")
    try:
        ir = typed_math_ir_v2_from_dict(payload.ir, source_lengths=payload.source_lengths)
        result = execute_operation_dag(
            ir,
            payload.nodes,
            payload.plan_fingerprint,
            confirmed=payload.confirmed,
            request_id=_scoped_dag_request_id(request, payload.request_id),
            source_lengths=payload.source_lengths,
        )
    except DAGValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.code) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="ساختار Typed Math IR v2 معتبر نیست.") from exc
    return result


@app.post("/api/math/cancel-dag")
def cancel_math_dag_route(payload: MathDAGCancelRequest, request: Request) -> dict:
    from .multi_operation import CANCELLATIONS
    scoped_id = _scoped_dag_request_id(request, payload.request_id)
    requested = CANCELLATIONS.cancel(scoped_id)
    return {
        "status": "cancellation_requested" if requested else "not_active",
        "cancellation_requested": requested,
        "execution_performed": False,
        "persistence": "disabled",
    }


@app.get("/api/ai/provider-status")
def ai_provider_status_route() -> dict:
    from .provider_gateway import provider_status
    return provider_status()


@app.get("/api/chat/capabilities")
def chat_capabilities_route() -> dict:
    """Disclose the exact conversational scope; no external model is active."""
    return chat_capabilities()


@app.post("/api/chat/propose")
def chat_propose_route(payload: ChatProposeRequest) -> dict:
    """Parse a user request into a typed proposal; never execute or persist it."""
    try:
        return propose_chat_turn(payload.text)
    except ProposalError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail="متن قابل تبدیل به پیشنهاد امن نیست؛ از میزکار ساختاریافته استفاده کن.") from exc


@app.post("/api/chat/execute")
def chat_execute_route(payload: ChatExecuteRequest) -> dict:
    """Execute a reviewed proposal and return an answer only after verifier PASS."""
    try:
        return execute_chat_proposal(payload.model_dump())
    except ProposalError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail="اجرای پیشنهاد متوقف شد؛ ورودی را دوباره بررسی کن.") from exc

@app.post("/api/chat/execute-ir-v2")
def chat_execute_ir_v2_route(payload: ChatExecuteIRV2Request) -> dict:
    """Execute a confirmed IR v2 chat proposal through isolated compute and verification."""
    from .conversation import execute_chat_ir_v2_proposal
    try:
        return execute_chat_ir_v2_proposal(payload.model_dump())
    except ProposalError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail="اجرای پیشنهاد IR v2 متوقف شد؛ ورودی را دوباره بررسی کن.") from exc


# FAHMYAR Cognitive Core 1.0-alpha1 (opt-in provider; no default outbound calls)
from .cognitive.factory import build_default_agent as _build_cognitive_agent
from .cognitive.api import build_router as _build_cognitive_router
app.include_router(_build_cognitive_router(_build_cognitive_agent()))

@app.get("/cognitive", include_in_schema=False)
def cognitive_home():
    return FileResponse(ASSET_ROOT / "web" / "cognitive" / "index.html")
