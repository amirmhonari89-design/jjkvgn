from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
import json
from pathlib import Path

from fahmyar_core import __version__
from fahmyar_core.api import app
from fahmyar_core.math_workbench import supported_math_operations

client = TestClient(app)


def test_health_exposes_separate_math_engine_version_and_count():
    response = client.get('/api/health')
    assert response.status_code == 200
    payload = response.json()
    assert payload['product_version'] == __version__
    assert payload['math_engine_version'] == '0.6.0-alpha'
    assert payload['math_operation_count'] == 126


def test_math_solve_api_returns_structured_exact_answer():
    response = client.post('/api/math/solve', json={
        'operation': 'algebra.polynomial.solve',
        'data': {'equation': 'x^2 - 5x + 6 = 0'},
    })
    assert response.status_code == 200
    output = response.json()
    assert output['status'] == 'solved'
    assert output['result']['roots'] == ['2', '3']
    schema = json.loads((Path(__file__).resolve().parents[1] / 'schemas' / 'math_workbench_output_v1.json').read_text(encoding='utf-8'))
    Draft202012Validator(schema).validate(output)


def test_math_solve_api_rejects_unknown_top_level_fields_without_reflection():
    secret = 'PRIVATE-SENTINEL'
    response = client.post('/api/math/solve', json={
        'operation': 'arithmetic.evaluate', 'data': {'expression': '2+2'}, 'secret': secret,
    })
    assert response.status_code == 422
    assert secret not in response.text


def test_math_solve_api_returns_explicit_out_of_scope_result():
    response = client.post('/api/math/solve', json={
        'operation': 'topology.classify', 'data': {'space': 'R2'},
    })
    assert response.status_code == 200
    output = response.json()
    assert output['status'] == 'unsupported_scope'
    assert output['code'] == 'unsupported_operation'


def test_math_workbench_is_available_in_browser_assets_without_unsafe_sinks():
    page = client.get('/')
    script = client.get('/static/app.js')
    assert page.status_code == 200
    assert 'math-workbench' in page.text
    assert script.status_code == 200
    for sink in ('innerHTML', 'outerHTML', 'eval(', 'new Function', 'localStorage'):
        assert sink not in script.text


def test_every_supported_math_operation_is_exposed_in_the_ui():
    import re

    html = client.get('/').text
    operation_select = html.split('<select id="mathOperation"', 1)[1].split('</select>', 1)[0]
    ui_operations = set(re.findall(r'<option value="([a-z0-9_.]+)">', operation_select))
    api_operations = {item['operation'] for item in supported_math_operations()}
    assert api_operations == ui_operations
    assert len(api_operations) == 126

def test_complex_number_api_returns_exact_fractional_result():
    response = client.post('/api/math/solve', json={
        'operation': 'complex.divide',
        'data': {'a': {'real': '1', 'imaginary': '2'}, 'b': {'real': '3', 'imaginary': '-1'}},
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload['status'] == 'solved'
    assert payload['result']['exact'] == '1/10 + 7/10i'


def test_math_operations_endpoint_lists_all_supported_operations():
    response = client.get('/api/math/operations')
    assert response.status_code == 200
    payload = response.json()
    assert payload['engine_version'] == '0.6.0-alpha'
    assert payload['count'] == 126
    assert len(payload['operations']) == 126
    assert any(item['operation'] == 'complex.divide' for item in payload['operations'])


def test_every_registry_operation_has_a_dynamic_form_template():
    import re
    js = (Path(__file__).resolve().parents[1] / 'web' / 'app.js').read_text(encoding='utf-8')
    start = js.index('const mathExamples = {')
    end = js.index('\n};', start)
    templates = set(re.findall(r"^\s*'([^']+)':\s*\{", js[start:end], re.M))
    registry = {item['operation'] for item in supported_math_operations()}
    assert templates == registry
    html = client.get('/').text
    assert 'mathDynamicForm' in html and 'mathFormStatus' in html


def test_math_capabilities_exposes_bounded_scope_and_phase_counts():
    response = client.get('/api/math/capabilities')
    assert response.status_code == 200
    payload = response.json()
    assert payload['operation_count'] == 126
    assert payload['phase_counts'] == {'A': 0, 'B': 64, 'C': 28, 'D': 19, 'E': 14, 'F': 1}
    assert payload['universal_math_claim'] is False
    assert payload['unsupported_is_explicit'] is True


def test_health_and_capabilities_disclose_planner_versions():
    health = client.get('/api/health').json()
    capabilities = client.get('/api/math/capabilities').json()
    assert health['math_planner_version'] == '0.3.0'
    assert health['math_ir_preview_version'] == '1.1'
    assert capabilities['planner_version'] == '0.3.0'
    assert capabilities['math_ir_preview_version'] == '1.1'


def test_math_solve_api_reports_isolated_execution_measurements_and_bounds():
    response = client.post('/api/math/solve', json={
        'operation': 'algebra.polynomial.solve',
        'data': {'equation': 'x^2-2=0'},
    })
    assert response.status_code == 200
    output = response.json()
    controls = output['execution_isolation']
    assert output['verification']['status'] == 'pass'
    assert controls['memory_enforced'] is True
    assert controls['cpu_limit_seconds'] == 8
    assert controls['memory_limit_bytes'] == 768 * 1024 * 1024
    assert controls['wall_timeout_seconds'] == 12
    assert controls['max_concurrent_workers_per_process'] == 2
    assert controls['overload_policy'] == 'reject_without_queue'
    assert 'worker_started_monotonic' not in controls
    assert controls['peak_rss_bytes'] > 0
    assert controls['peak_rss_bytes'] <= 768 * 1024 * 1024
    assert 0 <= controls['cpu_used_seconds'] < 8
    assert controls['worker_duration_seconds'] > 0


def test_math_capabilities_disclose_process_isolation_budget():
    payload = client.get('/api/math/capabilities').json()
    assert payload['math_execution_isolation'] == 'one_shot_resource_bounded_process'
    assert payload['math_worker_slots_per_process'] == 2
    assert payload['math_worker_cpu_limit_seconds'] == 8
    assert payload['math_worker_memory_limit_mib'] == 768
    assert payload['math_worker_wall_timeout_seconds'] == 12
    assert payload['math_worker_overload_policy'] == 'reject_without_queue'


def test_math_solve_api_validates_and_reports_redacted_typed_ir_v2_gate():
    source = "x^2 - 5*x + 6 = 0"
    response = client.post('/api/math/solve', json={
        'operation': 'algebra.polynomial.solve',
        'data': {'equation': source},
    })
    assert response.status_code == 200
    output = response.json()
    gate = output['typed_math_ir_v2']
    assert gate['schema_version'] == '2.0'
    assert gate['validation_status'] == 'PASS'
    assert gate['constraint_count'] == 1
    assert gate['raw_text_present'] is False
    assert output['execution_isolation']['typed_ir_v2_worker_gate'] == 'PASS'
    assert source not in response.text


def test_math_plan_api_preserves_v1_preview_and_exposes_v2_gate():
    source = "x^3 + 2*x"
    response = client.post('/api/math/plan', json={
        'operation': 'calculus.derivative',
        'data': {'expression': source, 'variable': 'x', 'order': 1},
    })
    assert response.status_code == 200
    output = response.json()
    assert output['status'] == 'planned'
    assert output['ir']['operation'] == 'calculus.derivative'
    assert output['ir']['input_contract_status'] == 'FIELD_SET_PASS'
    assert output['typed_math_ir_v2']['schema_version'] == '2.0'
    assert output['typed_math_ir_v2']['validation_status'] == 'PASS'
    assert output['typed_math_ir_v2']['raw_text_present'] is False
    assert source not in response.text


def test_capabilities_publish_explicit_v1_compatibility_policy():
    capabilities = client.get('/api/math/capabilities').json()
    assert capabilities['typed_math_ir_schema_version'] == '2.0'
    assert capabilities['typed_math_ir_v1_compatibility'] == (
        'preserved_until_separately_versioned_deprecation'
    )
    assert capabilities['typed_math_ir_v2_active_paths'] == [
        'math_plan_preflight',
        'math_solve_preflight',
        'math_solve_worker_revalidation',
        'chat_proposal_preflight',
        'chat_execute_worker_revalidation',
    ]
    assert capabilities['typed_math_ir_v2_kernel_consumption'] == (
        'legacy_structured_arguments_after_worker_validation'
    )
    assert capabilities['typed_math_ir_v2_mapping_completeness'] == (
        'PARTIAL_OPERATION_SEMANTICS'
    )
