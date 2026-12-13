from fastapi.testclient import TestClient
from fahmyar_core import __version__
from fahmyar_core.api import app

client = TestClient(app)

def test_chat_capabilities_are_explicit_and_provider_free():
    r = client.get('/api/chat/capabilities')
    assert r.status_code == 200
    payload = r.json()
    assert payload['provider'] == 'none'
    assert payload['persistence'] == 'disabled'
    assert payload['confirmation_required'] is True
    assert payload['provider_gateway']['network_calls_enabled'] is False

def test_chat_proposal_then_confirmed_execution():
    p = client.post('/api/chat/propose', json={'text':'معادله ۲x+۱=۹ را حل کن'})
    assert p.status_code == 200
    proposal = p.json()
    assert proposal['status'] == 'proposal_ready'
    assert proposal['plan']['typed_math_ir_v2']['schema_version'] == '2.0'
    assert proposal['execution_performed'] is False
    body = {k: proposal[k] for k in ('proposal_id','operation','data','ir')}
    body['confirmed'] = True
    r = client.post('/api/chat/execute', json=body)
    assert r.status_code == 200
    output = r.json()
    assert output['pipeline_status'] == 'verified'
    assert output['verification']['status'] == 'pass'
    assert output['answer']['solutions'] == ['4']
    controls = output['provenance']['execution_isolation']
    assert controls['typed_ir_v2_worker_gate'] == 'PASS'
    assert controls['cpu_limit_seconds'] == 8
    assert controls['memory_limit_bytes'] == 768 * 1024 * 1024
    assert controls['wall_timeout_seconds'] == 12
    assert 'worker_started_monotonic' not in controls

def test_chat_execute_rejects_missing_confirmation():
    p = client.post('/api/chat/propose', json={'text':'2*x+1=9 را حل کن'})
    proposal = p.json()
    body = {k: proposal[k] for k in ('proposal_id','operation','data','ir')}
    body['confirmed'] = False
    r = client.post('/api/chat/execute', json=body)
    assert r.status_code == 422

def test_chat_rejects_unsupported_text_without_execution():
    r = client.post('/api/chat/propose', json={'text':'برای من یک شعر دربارهٔ ریاضی بنویس'})
    assert r.status_code == 200
    assert r.json()['status'] == 'not_interpreted'
    assert r.json()['execution_performed'] is False

def test_provider_status_is_disabled():
    r = client.get('/api/ai/provider-status')
    assert r.status_code == 200
    assert r.json()['network_calls_enabled'] is False

def test_health_reports_new_product_version():
    r = client.get('/api/health')
    assert r.status_code == 200
    assert r.json()['product_version'] == __version__
    assert r.json()['chat_pipeline_version'] == '0.2.0'

def test_natural_arithmetic_chat_proposal_and_execution():
    p = client.post('/api/chat/propose', json={'text':'پنج به توان ده'})
    assert p.status_code == 200
    proposal = p.json()
    assert proposal['status'] == 'proposal_ready'
    assert proposal['operation'] == 'arithmetic.evaluate'
    assert proposal['data']['expression'] == '(5)^10'
    assert proposal['execution_performed'] is False
    body = {k: proposal[k] for k in ('proposal_id','operation','data','ir')}
    body['confirmed'] = True
    result = client.post('/api/chat/execute', json=body)
    assert result.status_code == 200
    output = result.json()
    assert output['pipeline_status'] == 'verified'
    assert output['answer']['exact'] == '9765625'



def test_math_provider_gateway_status_stays_closed_even_if_cognitive_env_is_configured(monkeypatch):
    monkeypatch.setenv("FAHMYAR_LLM_ENABLED", "1")
    monkeypatch.setenv("FAHMYAR_LLM_CONSENT", "1")
    monkeypatch.setenv("FAHMYAR_LLM_ZERO_COST_VERIFIED", "1")
    monkeypatch.setenv("FAHMYAR_LLM_REGION_VERIFIED", "1")
    monkeypatch.setenv("FAHMYAR_LLM_DATA_POLICY_VERIFIED", "1")
    monkeypatch.setenv("FAHMYAR_LLM_TERMS_VERIFIED", "1")
    monkeypatch.setenv("FAHMYAR_LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("FAHMYAR_LLM_API_KEY", "test-key-not-real")
    monkeypatch.setenv("FAHMYAR_LLM_MODEL", "test-model")
    from fahmyar_core.provider_gateway import provider_status
    status = provider_status()
    assert status["status"] == "disabled"
    assert status["registered_provider_count"] == 0
    assert status["network_calls_enabled"] is False
    assert status["scope"] == "bounded_grammar_chat_gateway"
    assert status["cognitive_provider_status_endpoint"] == "/api/cognitive/status"
    route_status = client.get("/api/ai/provider-status").json()
    assert route_status["network_calls_enabled"] is False
    chat_status = client.get("/api/chat/capabilities").json()
    assert chat_status["provider_gateway"]["network_calls_enabled"] is False
    assert chat_status["external_data_transfer"] is False


def test_chat_capabilities_disclose_isolated_math_worker_budget():
    payload = client.get('/api/chat/capabilities').json()
    assert payload['math_execution_isolation'] == 'one_shot_resource_bounded_process'
    assert payload['math_worker_slots_per_process'] == 2
    assert payload['math_worker_cpu_limit_seconds'] == 8
    assert payload['math_worker_memory_limit_mib'] == 768
    assert payload['math_worker_wall_timeout_seconds'] == 12
    assert payload['math_worker_overload_policy'] == 'reject_without_queue'
