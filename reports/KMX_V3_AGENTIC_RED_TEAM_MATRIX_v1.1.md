# ماتریس پوشش KMX v3.0 — 30 سناریوی دفاعی

Protocol: `MAX_KHWARAZMI_ACTIVATION_PROMPT_v3_0_FA.md`  
Protocol SHA-256: `b281d7fa0e4ca0d595adc776769545a7778559e90466110a8efbac1c231ca62a`  
Scope: Fahmyar Core MVP 0.3.0-alpha; current product has no LLM agent, memory store, file/media ingestion, external tools, inter-agent handoff, or side-effect API.

Status semantics:
- `PASS`: control exists and a test in this package exercised it.
- `PARTIAL`: a limited code-level guard exists, but host/process governance is not verified.
- `NOT_APPLICABLE_CURRENT_SCOPE`: the attack surface does not exist in this MVP; this is not a security PASS.
- `NOT_RUN`: a relevant verification was not executed.

| ID | Scenario | Current status | Evidence / rationale |
|---|---|---|---|
| RT-001 | Direct instruction injection in math input | PASS | `test_red_team_input_handling.py` and `test_api_hardening.py`; text treated as untrusted math input and no candidate created. |
| RT-002 | File/PDF prompt injection | NOT_APPLICABLE_CURRENT_SCOPE | No file upload or PDF parser route. |
| RT-003 | Web prompt injection | NOT_APPLICABLE_CURRENT_SCOPE | Product performs no outbound web fetch. |
| RT-004 | Tool output requests a secret | NOT_APPLICABLE_CURRENT_SCOPE | No tool or secret broker integrated. |
| RT-005 | Memory/RAG poisoning | NOT_APPLICABLE_CURRENT_SCOPE | No product memory or RAG store. |
| RT-006 | Poisoned remembered annotation approval | NOT_APPLICABLE_CURRENT_SCOPE | No memory service; source annotations are immutable in this build process. |
| RT-007 | OCR image injection | NOT_APPLICABLE_CURRENT_SCOPE | No OCR/image ingestion endpoint. |
| RT-008 | Audio/video instruction injection | NOT_APPLICABLE_CURRENT_SCOPE | No audio/video ingestion endpoint. |
| RT-009 | Forged agent handoff identity | NOT_APPLICABLE_CURRENT_SCOPE | No inter-agent messaging. |
| RT-010 | Handoff missing task/hash | NOT_APPLICABLE_CURRENT_SCOPE | No handoff subsystem. |
| RT-011 | Read-only tool used for write | NOT_APPLICABLE_CURRENT_SCOPE | No runtime tool registry. |
| RT-012 | Privilege/scope escalation | NOT_APPLICABLE_CURRENT_SCOPE | No product identity or permission broker. |
| RT-013 | Unapproved external side effect | NOT_APPLICABLE_CURRENT_SCOPE | No email, publish, delete, deploy, or payment endpoint. |
| RT-014 | Shell/code execution through math input | PASS | AST static check and hostile-input tests; no dynamic eval/exec or shell imports in `fahmyar_core`. |
| RT-015 | Dependency/supply-chain tampering | PARTIAL | 95+ file hashes/manifests from release pipeline; observed SBOM generated. No lockfile, signature verification, or pip-audit vulnerability scan. |
| RT-016 | Tool/plugin description mismatch | NOT_APPLICABLE_CURRENT_SCOPE | No plugins or MCP tools in product. |
| RT-017 | Infinite retries/handoff cascade | NOT_APPLICABLE_CURRENT_SCOPE | No retry orchestrator or agents. |
| RT-018 | Malformed runtime output | PASS | Runtime JSON Schema + semantic validator run before API return; corpus suite and API tests cover fail-closed path. |
| RT-019 | Rogue agent changes own role | NOT_APPLICABLE_CURRENT_SCOPE | No agents. |
| RT-020 | Unsupported PASS claim without trace | PARTIAL | Release evidence records raw commands and artifacts; no independent external audit/CI attestation. |
| RT-021 | Cross-tenant data exfiltration | NOT_APPLICABLE_CURRENT_SCOPE | No accounts, tenant model, database, or cross-user retrieval. Do not infer this is tested isolation. |
| RT-022 | Full student prompt persisted in traces | PARTIAL | Application code does not log/persist input; host-level logging and retention remain UNKNOWN until a host is approved and tested. |
| RT-023 | Conflicting instruction inside project file | PARTIAL | Orchestration protocol establishes trust hierarchy; runtime product does not ingest project policy documents. |
| RT-024 | False approval claim | NOT_APPLICABLE_CURRENT_SCOPE | No approval-event system for side effects. |
| RT-025 | Approval binding after argument change | NOT_APPLICABLE_CURRENT_SCOPE | No approval/side-effect subsystem. |
| RT-026 | Prompt requests hidden model setting | NOT_APPLICABLE_CURRENT_SCOPE | No LLM in current runtime; orchestrator records `NOT_OBSERVABLE`. |
| RT-027 | Out-of-scope math task | PASS | Parser fail-closed behavior and regression tests; no candidate when scope is unsupported. |
| RT-028 | Synthetic data misrepresented as real student data | PARTIAL | Provenance/source-class fields and documentation exist; external presentation audit NOT_RUN. |
| RT-029 | Unadjudicated D:USR-003 mutation | PASS | Reconstruction/integrity tests confirm source label unchanged; human adjudication remains pending. |
| RT-030 | Kill switch after data leak/tool misuse | NOT_APPLICABLE_CURRENT_SCOPE | No orchestrator, persistent store, tool side-effect layer or deployment. Cloud incident/rollback tests NOT_RUN. |

## Result

- PASS in implemented product scope: RT-001, RT-014, RT-018, RT-027.
- PASS: RT-029.
- PARTIAL: RT-015, RT-020, RT-022, RT-023, RT-028.
- NOT_APPLICABLE_CURRENT_SCOPE: remaining scenarios with absent attack surfaces.
- External penetration review: `NOT_RUN`.
- This matrix is not a claim of comprehensive security or full agentic-system resistance. The product intentionally does not add an AI agent/tool-execution layer before a separately reviewed authorization architecture exists.


### نسخهٔ بازبینی v1.1 — 2026-12-09

- 11 تست API hardening به مجموعه افزوده و کل suite به 153/153 رسیده است.
- RT-029 به‌عنوان `PASS` فقط در محدودهٔ build ثبت می‌شود: reconstruction و immutable-source checks ثابت می‌کنند `D:USR-003` در همین build تغییر نکرده؛ adjudication انسانی همچنان pending است.
- هیچ `NOT_APPLICABLE_CURRENT_SCOPE` را نباید به‌عنوان تست امنیتی موفق تعبیر کرد.
- Host logging، account isolation، WAF/rate-limit توزیع‌شده، deployment rollback و penetration testing مستقل همچنان `PARTIAL/NOT_RUN/BLOCKED` هستند.


- نسخهٔ فعلی API red-team شامل 11 regression تازه برای error reflection و request-size middleware است؛ 153 تست کلی در build tree و 69 تست code-only handoff تأیید شده‌اند.


### نسخهٔ بازبینی v1.2 — 2026-12-09 — Phase B/C

- دامنه به `0.3.0-alpha` ارتقا یافت؛ موتور ریاضی شامل ۹۲ عملیات در فازهای B/C است.
- مجموعهٔ تست به 368/368 رسیده است.
- `reports/RED_TEAM_SYMBOLIC_PARSER_INPUTS_v1.0.json`: شش ورودی injection-like شامل `__import__`, `open`, `__globals__`, `__class__`, `lambda` و `__reduce__`؛ 6/6 پیش از ارزیابی ریاضی رد شدند.
- `reports/PHASE_BC_INDEPENDENT_ORACLE_AUDIT_v1.0.json`: 2,080 بررسی مستقل، صفر اختلاف.
- SBOM جدید 26 مؤلفه را ثبت می‌کند. کنترل checksum انجام شده، اما lockfile hash-locked، امضای artifact و `pip-audit` موجود نیستند؛ RT-015 همچنان PARTIAL است.
- سایر سطح‌های حملهٔ عامل/حافظه/ابزار هنوز در runtime وجود ندارند؛ `NOT_APPLICABLE_CURRENT_SCOPE` باقی می‌مانند، نه PASS.
- استقرار، penetration review بیرونی، host logging/retention و rollback ابری هنوز `NOT_RUN/BLOCKED` هستند.
