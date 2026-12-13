const stepsRoot = document.getElementById('steps');
const roleNames = {
  equation: 'تبدیل معادله',
  arithmetic_check: 'بررسی محاسباتی',
  substitution_check: 'جایگذاری',
  answer_statement: 'اعلام پاسخ',
  unknown: 'نقش نامشخص'
};

function addStep(value = '', role = 'equation') {
  const row = document.createElement('div');
  row.className = 'step';

  const number = document.createElement('span');
  number.className = 'step-number';
  number.setAttribute('aria-hidden', 'true');

  const input = document.createElement('input');
  input.className = 'step-expression math-input';
  input.dir = 'ltr';
  input.autocomplete = 'off';
  input.spellcheck = false;
  input.placeholder = 'مثلاً: 3x=33';
  input.maxLength = 500;
  input.value = value;
  input.setAttribute('aria-label', 'عبارت گام');

  const select = document.createElement('select');
  select.className = 'step-role';
  select.setAttribute('aria-label', 'نقش گام');
  Object.entries(roleNames).forEach(([key, label]) => {
    const option = document.createElement('option');
    option.value = key;
    option.textContent = label;
    select.appendChild(option);
  });
  select.value = role;

  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'remove';
  remove.textContent = 'حذف';
  remove.setAttribute('aria-label', 'حذف این گام');
  remove.addEventListener('click', () => {
    row.remove();
    renumberSteps();
  });
  row.append(number, input, select, remove);
  stepsRoot.appendChild(row);
  renumberSteps();
}

function renumberSteps() {
  [...stepsRoot.querySelectorAll('.step')].forEach((row, i) => {
    row.querySelector('.step-number').textContent = String(i + 1).padStart(2, '0');
  });
}

addStep('3x-12=21', 'equation');
addStep('3x=33', 'equation');
addStep('x=11', 'answer_statement');
document.getElementById('addStep').addEventListener('click', () => addStep());

const statusLabels = {
  correct: 'سازگار و کامل',
  incorrect: 'خطای قابل‌اثبات',
  incomplete_no_visible_error: 'ناقص؛ خطای قطعی دیده نشد',
  abstain_missing_context: 'اطلاعات مسئله کافی نیست',
  abstain_ambiguous_input: 'ورودی مبهم؛ نیازمند تأیید',
  abstain_parse_failure: 'ساختار نوشتاری قابل‌خواندن نیست',
  abstain_unsupported_scope: 'خارج از دامنهٔ نسخه',
  abstain_invalid_expression: 'عبارت نامعتبر'
};
const answerLabels = {
  correct: 'درست', incorrect: 'نادرست',
  not_available: 'پاسخی برای بررسی نیست', not_verifiable: 'قابل‌بررسی نیست'
};
const processLabels = {
  visible_steps_verified: 'گام‌های نمایان تأیید شد',
  partially_verified: 'بخشی از فرایند بررسی شد',
  not_verifiable: 'قابل‌تأیید نیست'
};
const reasonLabels = {
  missing_context: 'صورت مسئله ارائه نشده است.',
  ocr_unconfirmed_input: 'متن استخراج‌شده از تصویر هنوز تأیید نشده است.',
  unknown_character: 'نویسه‌ای ناشناخته در ورودی وجود دارد.',
  ambiguous_decimal_separator: 'جداکنندهٔ اعشار مبهم است.',
  whitespace_token_boundary: 'فاصله میان رقم‌ها مرز توکن است.',
  unsupported_adjacency: 'مجاورت نمادها به‌طور قطعی قابل تفسیر نیست.',
  ambiguous_implicit_product_after_division: 'ضرب ضمنی پس از تقسیم مبهم است.',
  ambiguous_variable_product: 'نسبت دو عبارت متغیردار در دامنه نیست.',
  line_role_undefined: 'نقش این خط تفسیر یکتایی ندارد.',
  line_role_structure_mismatch: 'ساختار خط با نقش انتخاب‌شده سازگار نیست.',
  answer_line_form_undefined: 'شکل پاسخ با الگوهای پشتیبانی‌شده سازگار نیست.',
  answer_statement_not_terminal: 'اعلام پاسخ در انتهای راه‌حل قرار ندارد.',
  substitution_pattern_unrecognized: 'ساختار جایگذاری قابل‌تأیید نیست.',
  unsupported_scope: 'عبارت خارج از دامنهٔ ریاضی این نسخه است.',
  unsupported_power: 'توان در دامنهٔ این نسخه نیست.',
  unsupported_root: 'ریشه در دامنهٔ این نسخه نیست.',
  unsupported_absolute_value: 'قدر مطلق در دامنهٔ این نسخه نیست.',
  unsupported_function: 'تابع در دامنهٔ این نسخه نیست.',
  unsupported_variable: 'متغیر یا شناسهٔ دیگری پشتیبانی نمی‌شود.',
  nonlinear_equation: 'معادله غیرخطی است.',
  nonlinear_product: 'ضرب دو عبارت متغیردار پشتیبانی نمی‌شود.',
  variable_denominator: 'مخرج متغیردار پشتیبانی نمی‌شود.',
  unsupported_operator: 'عملگر خارج از دامنه است.',
  malformed_syntax: 'ساختار نحوی عبارت نامعتبر است.',
  unbalanced_parentheses: 'پرانتزها متوازن نیستند.',
  missing_operand: 'یک عملوند لازم وجود ندارد.',
  invalid_numeric_literal: 'عدد واردشده معتبر نیست.',
  division_by_zero: 'تقسیم بر صفر مجاز نیست.'
};

function showResult(data) {
  const result = document.getElementById('result');
  result.hidden = false;
  document.getElementById('status').textContent = statusLabels[data.status] || data.status;
  document.getElementById('status').dataset.state = data.status;
  document.getElementById('explanation').textContent = data.explanation;
  document.getElementById('answerCheck').textContent = answerLabels[data.answer_check] || data.answer_check;
  document.getElementById('process').textContent = processLabels[data.process_assessment] || data.process_assessment;
  const stepText = data.first_error_step != null
    ? `خطا در گام ${data.first_error_step}`
    : data.abstain_step != null ? `توقف در گام ${data.abstain_step}` : '—';
  document.getElementById('errorStep').textContent = stepText;
  const candidate = data.answer_candidate?.value ?? data.answer_candidate_solution_set?.solution_set ?? '—';
  document.getElementById('candidate').textContent = candidate;

  const evidence = document.getElementById('evidence');
  if (data.evidence) {
    evidence.hidden = false;
    const previous = data.evidence.previous_expression || '—';
    const current = data.evidence.current_expression || '—';
    evidence.textContent = `گام پیشین: ${previous}\nگام بررسی‌شده: ${current}\nنتیجه: ${data.evidence.failed_assertion || '—'}`;
  } else if (data.abstain_reason) {
    evidence.hidden = false;
    evidence.textContent = `دلیل توقف: ${reasonLabels[data.abstain_reason] || data.abstain_reason}`;
  } else {
    evidence.hidden = true;
    evidence.textContent = '';
  }
  document.getElementById('json').textContent = JSON.stringify(data, null, 2);
}

document.getElementById('analyze').addEventListener('click', async () => {
  const button = document.getElementById('analyze');
  button.disabled = true;
  button.textContent = 'در حال تحلیل…';
  const payload = {
    equation: document.getElementById('equation').value,
    input_mode: document.getElementById('mode').value,
    steps: [...stepsRoot.querySelectorAll('.step')].map(row => ({
      expression: row.querySelector('.step-expression').value,
      line_role: row.querySelector('.step-role').value
    })).filter(step => step.expression.trim())
  };
  try {
    const response = await fetch('/api/analyze', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    if (!response.ok) throw new Error('درخواست تحلیل پذیرفته نشد؛ متن یا تعداد گام‌ها را بررسی کن.');
    showResult(await response.json());
    document.getElementById('result').scrollIntoView({behavior: 'smooth', block: 'start'});
  } catch (error) {
    alert(error.message || 'ارتباط با موتور تحلیل برقرار نشد.');
  } finally {
    button.disabled = false;
    button.textContent = 'تحلیل راه‌حل ←';
  }
});

fetch('/api/health')
  .then(response => response.json())
  .then(data => {
    const health = document.getElementById('health');
    const phases = data.math_phase_counts || {};
    health.textContent = `موتور خطی ${data.scope_version} · میزکار ${data.math_engine_version} (${data.math_operation_count} عملیات؛ B:${phases.B || 0} / C:${phases.C || 0} / D:${phases.D || 0} / E:${phases.E || 0} / F:${phases.F || 0}) · پردازش سمت سرور`;
    health.dataset.ready = 'true';
  })
  .catch(() => {
    document.getElementById('health').textContent = 'موتور تحلیل در دسترس نیست؛ رابط به‌تنهایی تحلیل انجام نمی‌دهد.';
  });

// Structured mathematics workbench: the server remains the sole decision engine.
const mathOperation = document.getElementById('mathOperation');
const mathData = document.getElementById('mathData');
const operationSearch = document.getElementById('operationSearch');
operationSearch.addEventListener('input', () => {
  const query = operationSearch.value.trim().toLocaleLowerCase();
  [...mathOperation.querySelectorAll('optgroup')].forEach(group => {
    let visible = 0;
    [...group.querySelectorAll('option')].forEach(option => {
      const match = !query || `${option.value} ${option.textContent} ${group.label}`.toLocaleLowerCase().includes(query);
      option.hidden = !match;
      if (match) visible += 1;
    });
    group.hidden = visible === 0;
  });
});
const mathExamples = {
  'arithmetic.evaluate': {expression: '1/2 + 3/4 * 2'},
  'arithmetic.sqrt': {value: '2'},
  'fraction.simplify': {numerator: 42, denominator: 56},
  'percentage.of': {percent: 15, value: 240},
  'percentage.change': {old: 80, new: 100},
  'ratio.simplify': {values: [12, 18, 30]},
  'ratio.split': {values: [2, 3, 5], total: 200},
  'algebra.polynomial.simplify': {expression: '2x^2 + 3x - 4 + x^2 - 5x + 1'},
  'algebra.polynomial.evaluate': {expression: 'x^2 + 1', at: 3},
  'algebra.polynomial.solve': {equation: 'x^2 - 5x + 6 = 0'},
  'algebra.inequality.solve': {inequality: 'x^2 - 5x + 6 >= 0'},
  'algebra.polynomial.derivative': {expression: '3x^3 - 2x + 7'},
  'calculus.polynomial.integral': {expression: '2x + 3'},
  'calculus.polynomial.definite_integral': {expression: '2x', lower: 0, upper: 3},
  'sequences.arithmetic': {first: 2, difference: 3, n: 5},
  'sequences.geometric': {first: 2, ratio: 3, n: 4},
  'number_theory.gcd': {values: [84, 126, 210]},
  'number_theory.lcm': {values: [12, 18, 30]},
  'number_theory.is_prime': {value: 997},
  'number_theory.factorize': {value: 360},
  'combinatorics.factorial': {n: 6},
  'combinatorics.permutation': {n: 8, r: 3},
  'combinatorics.combination': {n: 8, r: 3},
  'statistics.describe': {values: [2, 3, 3, 5, 7, 8, 8, 8]},
  'probability.classical': {favorable: 3, total: 8},
  'probability.complement': {p: '3/8'},
  'probability.union': {p_a: '1/2', p_b: '1/3', p_intersection: '1/6'},
  'probability.independent_product': {p_a: '1/2', p_b: '1/4', independent: true},
  'probability.conditional': {p_intersection: '1/8', p_b: '1/2'},
  'geometry.area': {shape: 'circle', dimensions: {radius: 2}},
  'coordinate_geometry.distance': {point1: [0, 0], point2: [3, 4]},
  'coordinate_geometry.midpoint': {point1: [1, 2], point2: [5, 8]},
  'coordinate_geometry.slope': {point1: [0, 1], point2: [2, 5]},
  'geometry.perimeter': {shape: 'rectangle', dimensions: {length: 8, width: 3}},
  'geometry.volume': {shape: 'cylinder', dimensions: {radius: 2, height: 5}},
  'geometry.surface_area': {shape: 'sphere', dimensions: {radius: 3}},
  'linear_algebra.determinant': {matrix: [[2, 1], [1, -1]]},
  'linear_algebra.solve_system': {matrix: [[2, 1], [1, -1]], vector: [5, 1]},
  'vectors.add': {a: [1, 2, 3], b: [4, 5, 6]},
  'vectors.subtract': {a: [4, 5, 6], b: [1, 2, 3]},
  'vectors.dot': {a: [1, 2, 3], b: [4, 5, 6]},
  'vectors.magnitude': {a: [3, 4, 0]},
  'vectors.cross': {a: [1, 2, 3], b: [4, 5, 6]},
  'linear_algebra.inverse': {matrix: [[1, 2], [3, 4]]},
  'complex.add': {a: {real: '1', imaginary: '2'}, b: {real: '3', imaginary: '-1'}},
  'complex.subtract': {a: {real: '1', imaginary: '2'}, b: {real: '3', imaginary: '-1'}},
  'complex.multiply': {a: {real: '1', imaginary: '2'}, b: {real: '3', imaginary: '-1'}},
  'complex.divide': {a: {real: '1', imaginary: '2'}, b: {real: '3', imaginary: '-1'}},
  'complex.conjugate': {value: {real: '1', imaginary: '2'}},
  'complex.modulus': {value: {real: '1', imaginary: '2'}},
  'complex.power_integer': {value: {real: '1', imaginary: '2'}, exponent: 2},
  'trigonometry.special_angle': {function: 'sin', angle_degrees: 30},
  'symbolic.simplify': {expression: '(x^2-1)/(x-1)'},
  'symbolic.expand': {expression: '(x+1)^3'},
  'symbolic.factor': {expression: 'x^2-5x+6'},
  'symbolic.cancel': {expression: '(x^2-1)/(x-1)'},
  'symbolic.apart': {expression: '1/(x*(x+1))'},
  'school.solve_equation': {equation: 'sin(x)=0', variable: 'x'},
  'school.solve_inequality': {inequality: 'x^2-4>=0', variable: 'x'},
  'school.solve_system': {equations: ['2x+y=5', 'x-y=1'], variables: ['x', 'y']},
  'school.function_domain': {expression: '1/(x-2)', variable: 'x'},
  'school.function_range': {expression: 'x^2', variable: 'x', domain: ['-2', '3']},
  'school.evaluate_function': {expression: 'sin(x)+x^2', substitutions: {x: 'pi/2'}},
  'discrete.shortest_path': {nodes: ['A', 'B', 'C'], edges: [['A', 'B', 2], ['B', 'C', 3], ['A', 'C', 10]], start: 'A', goal: 'C'},
  'calculus.limit': {expression: 'sin(x)/x', variable: 'x', point: '0'},
  'calculus.derivative': {expression: 'exp(x)*sin(x)', variable: 'x', order: 2},
  'calculus.integral': {expression: 'exp(-x^2)', variable: 'x'},
  'calculus.series': {expression: 'exp(x)', variable: 'x', point: '0', order: 7},
  'multivariable.gradient': {expression: 'x^2*y+sin(x*y)', variables: ['x', 'y']},
  'multivariable.jacobian': {expressions: ['x^2+y', 'x*y'], variables: ['x', 'y']},
  'multivariable.hessian': {expression: 'x^2*y+y^3', variables: ['x', 'y']},
  'multivariable.divergence': {components: ['x^2', 'y^2'], variables: ['x', 'y']},
  'multivariable.curl': {components: ['-y', 'x', '0'], variables: ['x', 'y', 'z']},
  'multivariable.laplacian': {expression: 'x^2+y^2', variables: ['x', 'y']},
  'multivariable.double_integral': {expression: 'x+y', variables: ['x', 'y'], bounds: [['0', '1'], ['0', '2']]},
  'multivariable.critical_points': {expression: 'x^2+y^2', variables: ['x', 'y']},
  'differential_equations.solve_linear_ode': {independent: 'x', dependent: 'y', terms: [{order: 2, coefficient: '1'}, {order: 0, coefficient: '9'}], rhs: '0'},
  'linear_algebra.eigenvalues': {matrix: [[1, 2], [2, 1]]},
  'linear_algebra.eigenvectors': {matrix: [[2, 0], [0, 3]]},
  'linear_algebra.rank': {matrix: [[1, 2, 3], [2, 4, 6]]},
  'linear_algebra.rref': {matrix: [[1, 2, 3], [2, 4, 6]]},
  'linear_algebra.nullspace': {matrix: [[1, 2, 3], [2, 4, 6]]},
  'linear_algebra.diagonalize': {matrix: [[1, 0], [0, 2]]},
  'linear_algebra.characteristic_polynomial': {matrix: [[1, 2], [2, 1]], variable: 't'},
  'linear_algebra.trace': {matrix: [[1, 2], [2, 3]]},
  'statistics.linear_regression': {x: [1, 2, 3], y: [2, 4, 6]},
  'statistics.covariance': {x: [1, 2, 3], y: [2, 4, 6]},
  'statistics.correlation': {x: [1, 2, 3], y: [2, 4, 6]},
  'probability.distribution_summary': {distribution: 'normal', parameters: {mean: '0', standard_deviation: '1'}, at: '0'},
  'optimization.stationary_points': {expression: 'x^3-3x', variable: 'x'},
  'optimization.minimize_interval': {expression: '(x-2)^2', variable: 'x', lower: '0', upper: '5'},
  'optimization.maximize_interval': {expression: 'x*(4-x)', variable: 'x', lower: '0', upper: '4'},
  'numerical.bisection': {expression: 'x^2-2', variable: 'x', lower: '1', upper: '2', tolerance: '1e-10', max_iterations: 80},
  'numerical.newton': {expression: 'x^2-2', variable: 'x', initial: '1.5', tolerance: '1e-10', max_iterations: 80},
  'numerical.newton_system': {equations: ['x^2+y^2-5', 'x-y-1'], variables: ['x', 'y'], initial: {x: '2', y: '1'}, tolerance: '1e-9', max_iterations: 35},
  'numerical.simpson_integral': {expression: 'x^2', variable: 'x', lower: '0', upper: '1', subintervals: 200},
  'numerical.trapezoid_integral': {expression: 'x^2', variable: 'x', lower: '0', upper: '1', subintervals: 200},
  'numerical.rk4_ivp': {rhs: 'y', independent: 'x', dependent: 'y', x0: '0', y0: '1', x_end: '1', steps: 10},
  'number_theory.modular_power': {base: 7, exponent: 128, modulus: 13},
  'number_theory.modular_inverse': {value: 3, modulus: 11},
  'number_theory.chinese_remainder': {remainders: [2, 3, 2], moduli: [3, 5, 7]},
  'number_theory.divisors': {value: 36},
  'combinatorics.integer_partitions': {n: 20},
  'graph.dijkstra': {nodes: ['A', 'B', 'C'], edges: [['A', 'B', 2], ['B', 'C', 3], ['A', 'C', 10]], start: 'A', goal: 'C'},
  'graph.minimum_spanning_tree': {nodes: ['A', 'B', 'C'], edges: [['A', 'B', 2], ['B', 'C', 3], ['A', 'C', 10]]},
  'logic.truth_table': {expression: '(p -> q) <-> (!q -> !p)'},
  'statistics.mean_z_interval': {sample_mean: '10', population_sigma: '2', sample_size: 100, confidence: '0.95'},
  'statistics.proportion_wilson_interval': {successes: 56, sample_size: 100, confidence: '0.95'},
  'statistics.one_sample_z_test': {sample_mean: '10', hypothesized_mean: '9', population_sigma: '2', sample_size: 25, alternative: 'two-sided'},
  'proof.verify_identity': {left: '(x^2-1)/(x-1)', right: 'x+1'},
  'geometry.triangle_classify': {sides: [3, 4, 5]},
  'number_theory.chinese_remainder_general': {remainders: [2, 6], moduli: [4, 8]},
  'number_theory.euler_totient': {n: 36},
  'number_theory.mobius': {n: 30},
  'number_theory.miller_rabin_64': {n: 18446744073709551557},
  'graph.topological_sort': {nodes: ['A', 'B', 'C', 'D'], edges: [['A', 'C', 1], ['B', 'C', 1], ['C', 'D', 1]]},
  'graph.strongly_connected_components': {nodes: ['A', 'B', 'C', 'D'], edges: [['A', 'B', 1], ['B', 'A', 1], ['B', 'C', 1], ['C', 'D', 1], ['D', 'C', 1]]},
  'graph.maximum_flow': {nodes: ['s', 'a', 'b', 't'], edges: [['s', 'a', 3], ['s', 'b', 2], ['a', 'b', 1], ['a', 't', 2], ['b', 't', 3]], source: 's', sink: 't'},
  'geometry.polygon_area': {vertices: [[0, 0], [4, 0], [3, 3], [0, 2]]},
  'geometry.point_in_polygon': {vertices: [[0, 0], [4, 0], [4, 4], [0, 4]], point: [2, 3]},
  'numerical.adaptive_simpson_integral': {expression: 'sin(x)', variable: 'x', lower: '0', upper: 'pi', tolerance: '1e-8', max_depth: 16},
  'numerical.linear_solve': {matrix: [[3, 2], [1, 2]], vector: [5, 5]},
  'statistics.mean_t_interval': {sample_mean: '12.3', sample_standard_deviation: '2.1', sample_size: 20, confidence: '0.95'},
  'statistics.one_sample_t_test': {sample_mean: '12.3', hypothesized_mean: '11', sample_standard_deviation: '2.1', sample_size: 20, alternative: 'two-sided'},
  'statistics.welch_t_test': {sample_a: [4, 5, 6, 5, 7], sample_b: [2, 3, 4, 3, 5], alternative: 'two-sided'},
  'visualization.sample_function_2d': {expression: 'sin(x)', variable: 'x', lower: '-6.28', upper: '6.28', samples: 160}
};

const mathFieldLabels = {
  expression: 'عبارت یا تابع', equation: 'معادله', inequality: 'نامعادله',
  variable: 'متغیر', variables: 'فهرست متغیرها', lower: 'کران پایین', upper: 'کران بالا',
  initial: 'حدس اولیه', initial_point: 'نقطهٔ اولیه', x0: 'مقدار آغازین x', y0: 'مقدار آغازین y',
  x_end: 'پایان بازهٔ x', steps: 'تعداد گام‌ها', tolerance: 'تلورانس', max_iterations: 'حداکثر تکرار',
  subintervals: 'تعداد زیر‌بازه‌ها', rhs: 'طرف راست معادله', independent: 'متغیر مستقل', dependent: 'متغیر وابسته',
  equations: 'معادلات دستگاه', initial: 'نقطهٔ شروع', matrix: 'ماتریس', vector: 'بردار',
  a: 'بردار یا مقدار a', b: 'بردار یا مقدار b', point1: 'نقطهٔ اول', point2: 'نقطهٔ دوم',
  nodes: 'گره‌های گراف', edges: 'یال‌ها و وزن‌ها', start: 'گرهٔ آغاز', goal: 'گرهٔ مقصد',
  sides: 'طول ضلع‌های مثلث', left: 'طرف چپ', right: 'طرف راست',
  base: 'پایه', exponent: 'توان', modulus: 'پیمانه', value: 'مقدار',
  values: 'فهرست مقادیر', total: 'مجموع کل', numerator: 'صورت', denominator: 'مخرج',
  percent: 'درصد', old: 'مقدار قبلی', new: 'مقدار جدید', first: 'جملهٔ اول', difference: 'اختلاف',
  ratio: 'نسبت', n: 'تعداد / n', k: 'موفقیت‌ها / k', successes: 'تعداد موفقیت‌ها', sample_size: 'حجم نمونه',
  sample_mean: 'میانگین نمونه', population_sigma: 'انحراف معیار جامعه', hypothesized_mean: 'میانگین فرض‌شده',
  confidence: 'سطح اطمینان', alternative: 'فرض مقابل', remainders: 'باقی‌مانده‌ها', moduli: 'پیمانه‌ها',
  order: 'مرتبه', point: 'نقطه', domain: 'دامنه', bounds: 'کران‌ها', substitutions: 'جایگذاری‌ها',
  components: 'مولفه‌ها', distribution: 'توزیع', parameters: 'پارامترها', at: 'نقطهٔ ارزیابی',
  terms: 'جمله‌های معادله', start_value: 'مقدار آغازین', vertices: 'رأس‌های چندضلعی', point: 'نقطهٔ آزمون',
  source: 'مبدأ جریان', sink: 'مقصد جریان', capacity: 'ظرفیت یال', sample_a: 'نمونهٔ گروه A', sample_b: 'نمونهٔ گروه B',
  sample_standard_deviation: 'انحراف معیار نمونه', samples: 'تعداد نمونه‌های رسم', max_depth: 'حداکثر عمق تطبیق', n: 'عدد صحیح n'
};

function renderMathDynamicForm(operation, suppliedData = null) {
  const container = document.getElementById('mathDynamicForm');
  const status = document.getElementById('mathFormStatus');
  container.replaceChildren();
  const template = suppliedData ?? mathExamples[operation];
  if (!template || typeof template !== 'object' || Array.isArray(template) || Object.keys(template).length === 0) {
    const note = document.createElement('p');
    note.className = 'field-hint';
    note.textContent = 'برای این عملیات نمونه‌ای بارگذاری نشده است؛ ورودی JSON پیشرفته را باز کن.';
    container.appendChild(note);
    status.textContent = 'فرم ساختاریافته خالی است.';
    return;
  }
  Object.entries(template).forEach(([key, initialValue]) => {
    const field = document.createElement('div');
    field.className = 'math-dynamic-field';
    const label = document.createElement('label');
    const controlId = `math-field-${key.replace(/[^a-zA-Z0-9_-]/g, '-')}`;
    label.htmlFor = controlId;
    label.textContent = mathFieldLabels[key] || key;
    let control;
    let valueType;
    if (Array.isArray(initialValue) || (initialValue !== null && typeof initialValue === 'object')) {
      control = document.createElement('textarea');
      control.rows = 3;
      control.value = JSON.stringify(initialValue, null, 2);
      valueType = 'json';
    } else if (typeof initialValue === 'boolean') {
      control = document.createElement('select');
      for (const [value, text] of [['true', 'درست'], ['false', 'نادرست']]) {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = text;
        control.appendChild(option);
      }
      control.value = String(initialValue);
      valueType = 'boolean';
    } else {
      control = document.createElement('input');
      control.type = 'text';
      control.value = String(initialValue);
      valueType = typeof initialValue === 'number' ? 'number' : 'string';
    }
    control.id = controlId;
    control.className = 'math-dynamic-control';
    control.dataset.field = key;
    control.dataset.valueType = valueType;
    control.dir = valueType === 'json' || valueType === 'string' ? 'ltr' : 'auto';
    control.spellcheck = false;
    control.autocomplete = 'off';
    control.addEventListener('input', syncMathFormToJson);
    control.addEventListener('change', syncMathFormToJson);
    field.append(label, control);
    container.appendChild(field);
  });
  status.textContent = 'مقادیر نمونه آماده‌اند؛ فیلدها را ویرایش کن یا JSON پیشرفته را باز کن.';
}

function syncMathFormToJson() {
  const container = document.getElementById('mathDynamicForm');
  const status = document.getElementById('mathFormStatus');
  const data = {};
  let invalid = false;
  for (const control of container.querySelectorAll('.math-dynamic-control')) {
    control.removeAttribute('aria-invalid');
    const key = control.dataset.field;
    const type = control.dataset.valueType;
    const raw = control.value;
    try {
      if (type === 'json') {
        const parsed = JSON.parse(raw);
        if (parsed === null || typeof parsed !== 'object') throw new Error('ساختار باید آرایه یا شیء JSON باشد.');
        data[key] = parsed;
      } else if (type === 'number') {
        const parsed = JSON.parse(raw);
        if (typeof parsed !== 'number' || !Number.isFinite(parsed)) throw new Error('عدد متناهی وارد کن.');
        data[key] = parsed;
      } else if (type === 'boolean') {
        data[key] = raw === 'true';
      } else {
        data[key] = raw;
      }
    } catch {
      control.setAttribute('aria-invalid', 'true');
      invalid = true;
    }
  }
  if (invalid) {
    status.textContent = 'یک یا چند فیلد معتبر نیست؛ JSON یا عدد را اصلاح کن.';
    status.dataset.state = 'error';
    return;
  }
  mathData.value = JSON.stringify(data, null, 2);
  status.textContent = 'ورودی‌ها معتبرند و با JSON پیشرفته همگام شدند.';
  status.dataset.state = 'ready';
}

function setMathExample(operation) {
  if (!mathExamples[operation]) return;
  mathOperation.value = operation;
  mathData.value = JSON.stringify(mathExamples[operation], null, 2);
  renderMathDynamicForm(operation, mathExamples[operation]);
}

mathData.addEventListener('change', () => {
  try {
    const parsed = JSON.parse(mathData.value);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('ساختار باید شیء JSON باشد.');
    renderMathDynamicForm(mathOperation.value, parsed);
    document.getElementById('mathFormStatus').textContent = 'فرم از روی JSON ویرایش‌شده بازسازی شد.';
  } catch {
    document.getElementById('mathFormStatus').textContent = 'JSON معتبر نیست؛ ورودی پیشرفته را اصلاح کن.';
    document.getElementById('mathFormStatus').dataset.state = 'error';
  }
});

mathOperation.addEventListener('change', () => setMathExample(mathOperation.value));
setMathExample(mathOperation.value); // Initialize the dynamic form and JSON editor on first load.

// v0.8.3-alpha: bounded, local-only JSON/CSV file preview; never auto-submits.
(() => {
  const fileInput = document.getElementById('mathImportFile');
  const formatInput = document.getElementById('mathImportFormat');
  const previewButton = document.getElementById('previewMathImport');
  const clearButton = document.getElementById('clearMathImport');
  const applyButton = document.getElementById('applyMathImport');
  const status = document.getElementById('mathImportStatus');
  const previewPanel = document.getElementById('mathImportPreview');
  const previewJson = document.getElementById('mathImportPreviewJson');
  let stagedImport = null;

  function resetPreview(message = 'هنوز فایلی انتخاب نشده است.') {
    stagedImport = null;
    previewPanel.hidden = true;
    previewJson.textContent = '';
    applyButton.disabled = true;
    status.textContent = message;
    status.dataset.state = '';
  }

  fileInput.addEventListener('change', () => {
    resetPreview(fileInput.files?.[0] ? 'فایل انتخاب شد؛ برای بررسی، پیش‌نمایش بگیر.' : 'هنوز فایلی انتخاب نشده است.');
    clearButton.disabled = !fileInput.files?.length;
  });

  previewButton.addEventListener('click', async () => {
    const file = fileInput.files?.[0];
    if (!file) {
      resetPreview('ابتدا یک فایل JSON یا CSV انتخاب کن.');
      status.dataset.state = 'error';
      return;
    }
    if (!window.FahmyarInputImport) {
      resetPreview('ماژول ورود فایل بارگذاری نشده است. صفحه را تازه‌سازی کن.');
      status.dataset.state = 'error';
      return;
    }
    if (file.size > window.FahmyarInputImport.DEFAULT_MAX_BYTES) {
      resetPreview('حجم فایل از ۲۴ کیبی‌بایت بیشتر است.');
      status.dataset.state = 'error';
      return;
    }

    const extension = file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '';
    const selectedFormat = formatInput.value === 'auto' ? extension : formatInput.value;
    if (!['json', 'csv'].includes(selectedFormat)) {
      resetPreview('پسوند فایل باید .json یا .csv باشد، یا قالب را دستی انتخاب کن.');
      status.dataset.state = 'error';
      return;
    }

    previewButton.disabled = true;
    status.textContent = 'در حال خواندن فایل در همین مرورگر…';
    status.dataset.state = '';
    try {
      const bytes = await file.arrayBuffer();
      const text = new TextDecoder('utf-8', {fatal: true}).decode(bytes);
      const parsed = window.FahmyarInputImport.parseImport(text, selectedFormat);
      stagedImport = parsed;
      const payload = {format: parsed.format, operation: parsed.operation || mathOperation.value, data: parsed.data};
      previewJson.textContent = JSON.stringify(payload, null, 2);
      previewPanel.hidden = false;
      applyButton.disabled = false;
      status.textContent = parsed.format === 'csv'
        ? `پیش‌نمایش محلی آماده است: ${parsed.data.values.length} مقدار عددی. هنوز هیچ درخواستی ارسال نشده است.`
        : 'JSON معتبر است. ساختار فقط پیش‌نمایش شده و هنوز به سرور ارسال نشده است.';
      status.dataset.state = 'ready';
    } catch (error) {
      resetPreview(error?.message || 'فایل قابل پردازش نیست.');
      status.dataset.state = 'error';
    } finally {
      previewButton.disabled = false;
    }
  });

  applyButton.addEventListener('click', () => {
    if (!stagedImport || !stagedImport.data) return;
    if (stagedImport.operation) mathOperation.value = stagedImport.operation;
    mathData.value = JSON.stringify(stagedImport.data, null, 2);
    renderMathDynamicForm(mathOperation.value, stagedImport.data);
    document.getElementById('mathFormStatus').textContent = 'دادهٔ فایل به فرم منتقل شد؛ قبل از اجرای محاسبه آن را بازبینی کن.';
    document.getElementById('mathFormStatus').dataset.state = 'ready';
    applyButton.disabled = true;
    status.textContent = 'داده به فرم منتقل شد؛ هنوز هیچ محاسبه‌ای اجرا نشده است.';
    mathData.focus();
  });

  clearButton.addEventListener('click', () => {
    fileInput.value = '';
    clearButton.disabled = true;
    resetPreview();
  });
})();
document.getElementById('mathExample').addEventListener('change', (event) => {
  const examples = {
    arithmetic: 'arithmetic.evaluate',
    algebra: 'algebra.polynomial.solve',
    calculus: 'algebra.polynomial.derivative',
    geometry: 'geometry.area',
    statistics: 'statistics.describe',
    matrix: 'linear_algebra.solve_system',
    numerical: 'numerical.bisection',
    logic: 'logic.truth_table',
    proof: 'proof.verify_identity',
    numbertheory: 'number_theory.chinese_remainder'
  };
  const operation = examples[event.target.value];
  if (operation) setMathExample(operation);
  event.target.value = '';
});

function renderMathPlot(result) {
  const container = document.getElementById('mathPlotContainer');
  const svg = document.getElementById('mathPlot');
  const note = document.getElementById('mathPlotNote');
  if (!result || !Array.isArray(result.points)) {
    container.hidden = true;
    svg.replaceChildren();
    note.textContent = '';
    return;
  }
  const points = result.points.map(point => ({x: Number(point.x), y: point.y === null ? null : Number(point.y)}));
  const valid = points.filter(point => Number.isFinite(point.x) && Number.isFinite(point.y));
  if (valid.length < 2) {
    container.hidden = true;
    return;
  }
  const xMin = Math.min(...points.map(point => point.x));
  const xMax = Math.max(...points.map(point => point.x));
  let yMin = Math.min(...valid.map(point => point.y));
  let yMax = Math.max(...valid.map(point => point.y));
  if (yMin === yMax) { yMin -= 1; yMax += 1; }
  const yPad = (yMax - yMin) * 0.08;
  yMin -= yPad; yMax += yPad;
  const left = 54, right = 700, top = 24, bottom = 318;
  const sx = x => left + ((x - xMin) / (xMax - xMin)) * (right - left);
  const sy = y => bottom - ((y - yMin) / (yMax - yMin)) * (bottom - top);
  const ns = 'http://www.w3.org/2000/svg';
  const make = (name, attrs = {}) => {
    const node = document.createElementNS(ns, name);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
    return node;
  };
  svg.replaceChildren();
  const xAxisY = sy(0) >= top && sy(0) <= bottom ? sy(0) : bottom;
  const yAxisX = sx(0) >= left && sx(0) <= right ? sx(0) : left;
  svg.append(make('line', {x1:left, y1:xAxisY, x2:right, y2:xAxisY, class:'plot-axis'}));
  svg.append(make('line', {x1:yAxisX, y1:top, x2:yAxisX, y2:bottom, class:'plot-axis'}));
  let path = '';
  let active = false;
  for (const point of points) {
    if (!Number.isFinite(point.y) || !Number.isFinite(point.x)) {
      active = false;
      continue;
    }
    path += `${active ? 'L' : 'M'}${sx(point.x).toFixed(2)},${sy(point.y).toFixed(2)} `;
    active = true;
  }
  svg.append(make('path', {d:path.trim(), class:'plot-curve'}));
  const label = make('text', {x:left, y:15, class:'plot-label'});
  label.textContent = `${result.expression}  ·  ${result.variable}`;
  svg.append(label);
  const xLabel = make('text', {x:right, y:346, class:'plot-label', 'text-anchor':'end'});
  xLabel.textContent = `${xMin.toPrecision(4)}  …  ${xMax.toPrecision(4)}`;
  svg.append(xLabel);
  const yLabel = make('text', {x:left, y:346, class:'plot-label'});
  yLabel.textContent = `y: ${yMin.toPrecision(4)} … ${yMax.toPrecision(4)}`;
  svg.append(yLabel);
  note.textContent = `نمونه‌های معتبر: ${result.valid_samples} از ${result.requested_samples}. این نمودار تقریبی و مبتنی بر نمونه‌برداری است؛ شکاف‌ها به معنای نقاط تعریف‌نشده یا خارج از محدوده‌اند.`;
  container.hidden = false;
}

const mathPlanButton = document.getElementById('planMath');
mathPlanButton.addEventListener('click', async () => {
  mathPlanButton.disabled = true;
  mathPlanButton.textContent = 'در حال ساخت پیش‌نمایش…';
  const panel = document.getElementById('mathPlanPanel');
  const message = document.getElementById('mathPlanMessage');
  try {
    if (document.querySelector('#mathDynamicForm [aria-invalid="true"]')) {
      throw new Error('ابتدا فیلدهای نامعتبر فرم را اصلاح کن.');
    }
    let data;
    try {
      data = JSON.parse(mathData.value);
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('ساختار باید شیء JSON باشد.');
    } catch {
      throw new Error('داده باید JSON معتبر و از نوع شیء باشد.');
    }
    const response = await fetch('/api/math/plan', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({operation: mathOperation.value, data})
    });
    if (!response.ok) throw new Error('پیش‌نمایش مسیر حل دریافت نشد.');
    const plan = await response.json();
    panel.hidden = false;
    document.getElementById('mathPlanTitle').textContent = plan.status === 'planned'
      ? 'پیش‌نمایش آماده است؛ هنوز محاسبه نشده'
      : 'پیش‌نمایش نیازمند اصلاح ورودی';
    message.textContent = plan.status === 'planned'
      ? `خانوادهٔ حل‌گر: ${plan.solver_plan.solver_family} · فاز: ${plan.ir.phase} · اجرای حل: انجام نشده · راستی‌آزمایی: ${plan.verification_plan.status}`
      : `${plan.code || 'خطا'}: ${plan.message || 'برنامه‌ای ساخته نشد.'}`;
    document.getElementById('mathPlanJson').textContent = JSON.stringify(plan, null, 2);
    panel.scrollIntoView({behavior: 'smooth', block: 'nearest'});
  } catch (error) {
    panel.hidden = false;
    document.getElementById('mathPlanTitle').textContent = 'پیش‌نمایش ساخته نشد';
    message.textContent = error.message || 'درخواست انجام نشد.';
    document.getElementById('mathPlanJson').textContent = '';
  } finally {
    mathPlanButton.disabled = false;
    mathPlanButton.textContent = 'پیش‌نمایش مسیر حل';
  }
});

const mathSolveButton = document.getElementById('solveMath');
mathSolveButton.addEventListener('click', async () => {
  mathSolveButton.disabled = true;
  mathSolveButton.textContent = 'در حال حل…';
  const resultPanel = document.getElementById('mathResult');
  const message = document.getElementById('mathResultMessage');
  try {
    if (document.querySelector('#mathDynamicForm [aria-invalid="true"]')) {
      throw new Error('ابتدا فیلدهای نامعتبر فرم را اصلاح کن.');
    }
    let data;
    try {
      data = JSON.parse(mathData.value);
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('ساختار باید شیء JSON باشد.');
    } catch {
      throw new Error('داده باید JSON معتبر و از نوع شیء باشد. ورودی را اصلاح کن.');
    }
    const response = await fetch('/api/math/solve', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({operation: mathOperation.value, data})
    });
    if (!response.ok) throw new Error('درخواست ریاضی به‌درستی پردازش نشد.');
    const output = await response.json();
    resultPanel.hidden = false;
    document.getElementById('mathResultTitle').textContent = output.status === 'solved' ? 'نتیجهٔ محاسبه' : 'نیازمند اصلاح ورودی یا خارج از دامنه';
    message.textContent = output.status === 'solved'
      ? `شاخه: ${output.domain} · عملیات: ${output.operation} · وضعیت: ${output.status}`
      : `${output.code || 'خطا'}: ${output.message || 'نتیجه‌ای تولید نشد.'}`;
    document.getElementById('mathResultJson').textContent = JSON.stringify(output, null, 2);
    renderMathPlot(output.status === 'solved' ? output.result : null);
    resultPanel.scrollIntoView({behavior: 'smooth', block: 'nearest'});
  } catch (error) {
    resultPanel.hidden = false;
    document.getElementById('mathResultTitle').textContent = 'ورودی قابل‌پردازش نیست';
    message.textContent = error.message || 'درخواست انجام نشد.';
    document.getElementById('mathResultJson').textContent = '';
  } finally {
    mathSolveButton.disabled = false;
    mathSolveButton.textContent = 'حل مسئلهٔ ریاضی ←';
  }
});

document.getElementById('clearMath').addEventListener('click', () => {
  mathData.value = '{}';
  renderMathDynamicForm(mathOperation.value, {});
  document.getElementById('mathResult').hidden = true;
  document.getElementById('mathPlanPanel').hidden = true;
  document.getElementById('mathPlanMessage').textContent = '';
  document.getElementById('mathPlanJson').textContent = '';
  document.getElementById('mathResultMessage').textContent = '';
  document.getElementById('mathResultJson').textContent = '';
  renderMathPlot(null);
});

document.getElementById('copyMathResult').addEventListener('click', async () => {
  const content = document.getElementById('mathResultJson').textContent;
  if (!content) return;
  const button = document.getElementById('copyMathResult');
  try {
    await navigator.clipboard.writeText(content);
    button.textContent = 'کپی شد';
    window.setTimeout(() => { button.textContent = 'کپی خروجی JSON'; }, 1400);
  } catch {
    button.textContent = 'کپی در این مرورگر در دسترس نیست';
  }
});

let pendingFaProposal = null;
document.getElementById('interpretFa').addEventListener('click', async () => {
  const button = document.getElementById('interpretFa');
  const status = document.getElementById('faIntentStatus');
  const panel = document.getElementById('faIntentProposal');
  button.disabled = true;
  button.textContent = 'در حال بررسی الگو…';
  pendingFaProposal = null;
  panel.hidden = true;
  try {
    const text = document.getElementById('faIntentInput').value;
    const response = await fetch('/api/math/interpret-fa', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text})
    });
    if (!response.ok) throw new Error('متن قابل بررسی نیست؛ طول و ساختار را کنترل کن.');
    const proposal = await response.json();
    status.textContent = proposal.status === 'proposal_ready'
      ? 'پیشنهاد آماده است؛ هنوز اجرا نشده و باید بازبینی شود.'
      : proposal.message;
    status.dataset.state = proposal.status;
    if (proposal.status === 'proposal_ready') {
      pendingFaProposal = proposal;
      document.getElementById('faIntentMessage').textContent = proposal.message;
      document.getElementById('faIntentJson').textContent = JSON.stringify({operation: proposal.operation, data: proposal.data}, null, 2);
      panel.hidden = false;
    }
  } catch (error) {
    status.textContent = error.message || 'الگو بررسی نشد.';
    status.dataset.state = 'error';
  } finally {
    button.disabled = false;
    button.textContent = 'تبدیل به پیش‌نویس';
  }
});

document.getElementById('applyFaProposal').addEventListener('click', () => {
  if (!pendingFaProposal || pendingFaProposal.requires_confirmation !== true) return;
  setMathExample(pendingFaProposal.operation);
  mathData.value = JSON.stringify(pendingFaProposal.data, null, 2);
  renderMathDynamicForm(pendingFaProposal.operation, pendingFaProposal.data);
  document.getElementById('mathFormStatus').textContent = 'پیشنهاد متن فارسی به فرم منتقل شد؛ داده را بازبینی کن و برای اجرا دکمهٔ حل را جداگانه بزن.';
  document.getElementById('faIntentStatus').textContent = 'پیشنهاد فقط در فرم قرار گرفت؛ هیچ محاسبه‌ای انجام نشده است.';
  mathOperation.focus();
});

setMathExample('arithmetic.evaluate');



// Version 0.6: stateless practice mode. Challenge state stays in page memory only.
(() => {
  const skillSelect = document.getElementById('learningSkill');
  const generateButton = document.getElementById('generatePractice');
  const question = document.getElementById('learningQuestion');
  const answerInput = document.getElementById('learningAnswer');
  const checkButton = document.getElementById('checkLearning');
  const hintButton = document.getElementById('nextLearningHint');
  const feedback = document.getElementById('learningFeedback');
  const solution = document.getElementById('learningSolution');
  let activeChallenge = null;
  let hintIndex = 0;
  let activeHintCount = 0;

  function setFeedback(message, state = '') {
    feedback.textContent = message;
    feedback.dataset.state = state;
  }

  async function requestJson(path, payload) {
    const response = await fetch(path, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload),
      cache: 'no-store',
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || 'درخواست انجام نشد.');
    return data;
  }

  async function loadSkills() {
    try {
      const response = await fetch('/api/learning/skills', {cache: 'no-store'});
      if (!response.ok) throw new Error('فهرست مهارت‌ها در دسترس نیست.');
      const data = await response.json();
      skillSelect.replaceChildren();
      for (const skill of (data.skills || [])) {
        const option = document.createElement('option');
        option.value = skill.skill_id;
        option.textContent = skill.title_fa;
        option.dataset.description = skill.description_fa;
        option.dataset.answerFormat = skill.answer_format_fa;
        skillSelect.append(option);
      }
      skillSelect.disabled = !skillSelect.options.length;
      generateButton.disabled = skillSelect.disabled;
      if (!skillSelect.disabled) {
        question.textContent = skillSelect.selectedOptions[0].dataset.description || 'مهارت را انتخاب کن.';
      }
    } catch (error) {
      question.textContent = error.message || 'اتصال تمرین برقرار نشد.';
    }
  }

  skillSelect.addEventListener('change', () => {
    activeChallenge = null;
    answerInput.value = '';
    answerInput.disabled = true;
    checkButton.disabled = true;
    hintButton.disabled = true;
    solution.hidden = true;
    setFeedback('');
    question.textContent = skillSelect.selectedOptions[0]?.dataset.description || 'مهارت را انتخاب کن.';
  });

  generateButton.addEventListener('click', async () => {
    generateButton.disabled = true;
    setFeedback('در حال ساخت تمرین…');
    solution.hidden = true;
    try {
      const seed = Math.floor(Math.random() * 0x100000000);
      const data = await requestJson('/api/learning/practice', {
        skill_id: skillSelect.value, seed, count: 1,
      });
      const item = data.items?.[0];
      if (!item?.challenge_id || typeof item.question_fa !== 'string') throw new Error('ساختار تمرین معتبر نیست.');
      activeChallenge = item.challenge_id;
      hintIndex = 0;
      activeHintCount = item.hint_count;
      question.textContent = item.question_fa;
      answerInput.value = '';
      answerInput.placeholder = item.answer_format || 'پاسخ دقیق را وارد کن…';
      answerInput.disabled = false;
      checkButton.disabled = false;
      hintButton.disabled = false;
      setFeedback('تمرین آماده است. قبل از دیدن راهنما، خودت حلش کن.');
      answerInput.focus();
    } catch (error) {
      activeChallenge = null;
      setFeedback(error.message || 'تمرین ساخته نشد.', 'error');
    } finally {
      generateButton.disabled = false;
    }
  });

  hintButton.addEventListener('click', async () => {
    if (!activeChallenge || hintIndex >= activeHintCount) return;
    hintButton.disabled = true;
    try {
      const data = await requestJson('/api/learning/hint', {
        challenge_id: activeChallenge, hint_index: hintIndex,
      });
      hintIndex += 1;
      setFeedback(`راهنمای ${hintIndex}: ${data.hint}`, 'hint');
      hintButton.disabled = !data.has_more;
    } catch (error) {
      setFeedback(error.message || 'راهنما دریافت نشد.', 'error');
      hintButton.disabled = false;
    }
  });

  async function checkCurrentAnswer() {
    if (!activeChallenge || !answerInput.value.trim()) {
      setFeedback('ابتدا پاسخ خودت را وارد کن.', 'error');
      return;
    }
    checkButton.disabled = true;
    try {
      const data = await requestJson('/api/learning/check', {
        challenge_id: activeChallenge, answer: answerInput.value,
      });
      setFeedback(data.feedback_fa || 'پاسخ بررسی شد.', data.status);
      solution.replaceChildren();
      if (data.correct && Array.isArray(data.solution_steps_fa)) {
        for (const step of data.solution_steps_fa) {
          const li = document.createElement('li');
          li.textContent = step;
          solution.append(li);
        }
        solution.hidden = false;
        hintButton.disabled = true;
      }
      checkButton.disabled = Boolean(data.correct);
    } catch (error) {
      setFeedback(error.message || 'پاسخ بررسی نشد.', 'error');
      checkButton.disabled = false;
    }
  }

  checkButton.addEventListener('click', checkCurrentAnswer);
  answerInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') checkCurrentAnswer();
  });

  loadSkills();
})();


// v0.8.2-alpha: stateless verified chat. All untrusted content is rendered via textContent.
let pendingChatProposal = null;
let chatRequestController = null;
let chatExecutionController = null;
let chatRequestSequence = 0;
const CHAT_MESSAGE_LIMIT = 40;
const chatMessages = document.getElementById('chatMessages');
const chatInput = document.getElementById('chatInput');
const chatForm = document.getElementById('chatForm');
const sendChat = document.getElementById('sendChat');
const chatHint = document.getElementById('chatHint');

function scrollChatToBottom() {
  chatMessages.scrollTop = chatMessages.scrollHeight;
}
function expireVisibleChatProposals() {
  chatMessages.querySelectorAll('.chat-confirm').forEach((button) => {
    button.disabled = true;
    button.textContent = 'پیشنهاد قبلی منقضی شد؛ درخواست تازه بده';
  });
}
function trimChatMessages() {
  while (chatMessages.children.length > CHAT_MESSAGE_LIMIT) {
    chatMessages.removeChild(chatMessages.firstElementChild);
  }
}
function addChatMessage(role, text, state = '') {
  const article = document.createElement('article');
  article.className = `chat-message ${role}`;
  if (state) article.dataset.state = state;
  const name = document.createElement('span');
  name.className = 'chat-role';
  name.textContent = role === 'user' ? 'شما' : 'فهم‌یار';
  const paragraph = document.createElement('p');
  paragraph.textContent = text;
  article.append(name, paragraph);
  chatMessages.appendChild(article);
  trimChatMessages();
  scrollChatToBottom();
  return article;
}
function addProposalCard(proposal) {
  const article = document.createElement('article');
  article.className = 'chat-message assistant';
  const candidateOnly = proposal.status === 'candidate_ready';
  const name = document.createElement('span');
  name.className = 'chat-role';
  name.textContent = candidateOnly ? 'پیشنهاد ساختاری فارسی' : 'پیشنهاد قابل بازبینی';
  const paragraph = document.createElement('p');
  paragraph.textContent = proposal.message || 'پیشنهاد آمادهٔ بازبینی است.';
  const badge = document.createElement('span');
  badge.className = 'chat-proposal-label';
  badge.textContent = candidateOnly ? 'ساختار استخراج شد؛ اجرا پشتیبانی نمی‌شود' : 'هنوز اجرا نشده';
  const expressionPreview = document.createElement('p');
  expressionPreview.className = 'chat-expression-preview';
  expressionPreview.dir = 'ltr';
  expressionPreview.textContent = proposal.operation === 'arithmetic.evaluate'
    ? `عبارت تفسیرشده: ${proposal.data?.expression || ''}` : '';
  if (proposal.operation !== 'arithmetic.evaluate') expressionPreview.hidden = true;
  const pre = document.createElement('pre');
  pre.dir = 'ltr';
  pre.textContent = JSON.stringify({
    matched_template: proposal.matched_template || null,
    operation: proposal.operation || null,
    data: proposal.data || null,
    typed_math_ir_v2: proposal.ir || null,
    validation: proposal.ir_validation || null,
    execution_performed: proposal.execution_performed === true,
    persistence: proposal.persistence || 'unknown',
  }, null, 2);
  const details = document.createElement('details');
  const summary = document.createElement('summary');
  summary.textContent = candidateOnly
    ? 'نمایش ساختار معنایی استخراج‌شده (IR v2)'
    : 'نمایش Typed Math IR و دادهٔ استخراج‌شده';
  details.append(summary, pre);
  article.append(name, paragraph, badge);
  if (!expressionPreview.hidden) article.append(expressionPreview);
  article.append(details);
  if (!candidateOnly) {
    const confirm = document.createElement('button');
    confirm.type = 'button';
    confirm.className = 'primary chat-confirm';
    confirm.textContent = 'تأیید پیشنهاد و اجرای محاسبه';
    confirm.addEventListener('click', () => confirmChatProposal(confirm, proposal));
    article.append(confirm);
  }
  chatMessages.appendChild(article);
  trimChatMessages();
  scrollChatToBottom();
}
async function confirmChatProposal(button, proposal) {
  if (!pendingChatProposal || pendingChatProposal.proposal_id !== proposal.proposal_id) {
    button.disabled = true;
    button.textContent = 'این پیشنهاد دیگر فعال نیست؛ درخواست تازه بده';
    return;
  }
  if (chatExecutionController) chatExecutionController.abort();
  const controller = new AbortController();
  chatExecutionController = controller;
  button.disabled = true;
  button.textContent = 'در حال اجرا و راستی‌آزمایی…';
  try {
    const response = await fetch('/api/chat/execute', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({proposal_id: proposal.proposal_id, operation: proposal.operation,
        data: proposal.data, ir: proposal.ir, confirmed: true}),
      signal: controller.signal,
      cache: 'no-store',
    });
    const payload = await response.json();
    if (controller.signal.aborted || chatExecutionController !== controller) return;
    if (!response.ok) throw new Error(payload.detail || 'اجرای پیشنهاد رد شد.');
    if (pendingChatProposal?.proposal_id === proposal.proposal_id) pendingChatProposal = null;
    if (payload.pipeline_status === 'verified' && payload.verification?.status === 'pass' && payload.answer) {
      const answerText = proposal.operation === 'arithmetic.evaluate'
        ? `نتیجهٔ راستی‌آزمایی‌شده: ${payload.answer.exact}\n${payload.answer.decimal_approximation && payload.answer.decimal_approximation !== payload.answer.exact ? `تقریب اعشاری: ${payload.answer.decimal_approximation}\n` : ''}\n${(payload.explanation || []).join('\n')}\n\nراستی‌آزما: ${payload.verification.verifier_id} · PASS`
        : `نتیجهٔ راستی‌آزمایی‌شده\n${JSON.stringify(payload.answer, null, 2)}\n\n${(payload.explanation || []).join('\n')}\n\nVerifier: ${payload.verification.verifier_id} · PASS`;
      addChatMessage('assistant', answerText, 'verified');
    } else {
      const reasons = (payload.verification?.reasons || []).join('، ');
      addChatMessage('assistant', `جواب قطعی منتشر نشد.\nوضعیت: ${payload.pipeline_status || 'unknown'}\nراستی‌آزمایی: ${payload.verification?.status || 'unknown'}\nدلیل: ${reasons || 'شواهد کافی وجود ندارد.'}`, payload.pipeline_status || 'verification_unknown');
    }
  } catch (error) {
    if (error?.name !== 'AbortError' && chatExecutionController === controller) {
      if (pendingChatProposal?.proposal_id === proposal.proposal_id) pendingChatProposal = null;
      addChatMessage('assistant', error.message || 'اجرای درخواست انجام نشد.');
    }
  } finally {
    if (chatExecutionController === controller) {
      chatExecutionController = null;
      button.disabled = true;
      button.textContent = 'پیشنهاد یک‌بار مصرف بود؛ برای ادامه درخواست تازه بده';
      chatHint.textContent = 'درخواست‌ها ذخیره نمی‌شوند؛ برای مسئلهٔ تازه، متن جدیدی ارسال کن.';
    }
  }
}
async function submitChatText(text) {
  const userText = text.trim();
  if (userText.length < 3) {
    addChatMessage('assistant', 'درخواست باید دست‌کم ۳ نویسه داشته باشد.');
    return {completed: false, turnId: chatRequestSequence};
  }
  if (userText.length > 500) {
    addChatMessage('assistant', 'متن باید حداکثر ۵۰۰ نویسه باشد.');
    return {completed: false, turnId: chatRequestSequence};
  }

  if (chatRequestController) chatRequestController.abort();
  if (chatExecutionController) chatExecutionController.abort();
  chatExecutionController = null;
  pendingChatProposal = null;
  expireVisibleChatProposals();
  const turnId = ++chatRequestSequence;
  const controller = new AbortController();
  chatRequestController = controller;
  addChatMessage('user', userText);
  sendChat.disabled = true;
  sendChat.textContent = 'در حال بررسی…';
  chatHint.textContent = 'در حال ساخت پیشنهاد؛ هیچ محاسبه‌ای هنوز انجام نشده است.';
  try {
    const response = await fetch('/api/chat/propose', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({text: userText}),
      signal: controller.signal,
      cache: 'no-store',
    });
    const payload = await response.json();
    if (turnId !== chatRequestSequence || controller.signal.aborted) return {completed: false, turnId};
    if (!response.ok) throw new Error(payload.detail || 'درخواست قابل پردازش نیست.');
    if (payload.status === 'proposal_ready') {
      pendingChatProposal = payload;
      addProposalCard(payload);
      chatHint.textContent = 'پیشنهاد آماده است؛ اجرای آن به تأیید صریح تو نیاز دارد.';
    } else if (payload.status === 'candidate_ready') {
      // IR v2 word-problem candidates are display-only: no execution control is rendered.
      pendingChatProposal = null;
      addProposalCard(payload);
      chatHint.textContent = 'ساختار معنایی استخراج شد، اما هنوز به حل‌گر متصل نیست؛ هیچ محاسبه‌ای انجام نشده است.';
    } else {
      addChatMessage('assistant', payload.message || 'برای این متن پیشنهاد امنی ساخته نشد.');
      chatHint.textContent = 'در صورت نیاز از میزکار ساختاریافته استفاده کن.';
    }
    return {completed: true, turnId};
  } catch (error) {
    if (error?.name === 'AbortError' || turnId !== chatRequestSequence) return {completed: false, turnId};
    addChatMessage('assistant', error.message || 'ارتباط با API برقرار نشد.');
    chatHint.textContent = 'ارسال موفق نبود؛ متن درخواست در کادر بازگردانده شد.';
    return {completed: false, turnId};
  } finally {
    if (turnId === chatRequestSequence) {
      if (chatRequestController === controller) chatRequestController = null;
      sendChat.disabled = false;
      sendChat.textContent = 'ارسال درخواست ←';
      scrollChatToBottom();
    }
  }
}

chatForm.addEventListener('submit', event => {
  event.preventDefault();
  const value = chatInput.value;
  chatInput.value = '';
  submitChatText(value).then((result) => {
    if (!result.completed && result.turnId === chatRequestSequence && !chatInput.value) {
      chatInput.value = value;
      chatInput.focus();
    }
  });
});
chatInput.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
document.querySelectorAll('[data-chat-example]').forEach(button => {
  button.addEventListener('click', () => {
    chatInput.value = button.dataset.chatExample || '';
    chatInput.focus();
  });
});
document.getElementById('clearChat').addEventListener('click', () => {
  chatRequestSequence += 1;
  if (chatRequestController) chatRequestController.abort();
  if (chatExecutionController) chatExecutionController.abort();
  chatRequestController = null;
  chatExecutionController = null;
  pendingChatProposal = null;
  chatMessages.replaceChildren();
  addChatMessage('assistant', 'گفت‌وگو پاک شد. هیچ تاریخچه‌ای در سرور ذخیره نشده بود. برای شروع درخواست تازه‌ای بنویس.');
  chatInput.value = '';
  sendChat.disabled = false;
  sendChat.textContent = 'ارسال درخواست ←';
  chatHint.textContent = 'حداکثر ۵۰۰ نویسه · بدون ذخیرهٔ تاریخچه';
  chatInput.focus();
});
fetch('/api/chat/capabilities', {cache:'no-store'}).then(r => r.json()).then(data => {
  document.getElementById('chatMode').textContent = data.provider === 'none' ? 'دستور زبان محدود · بدون اتصال بیرونی' : 'مدل متصل';
}).catch(() => { document.getElementById('chatMode').textContent = 'API گفت‌وگو در دسترس نیست'; });
