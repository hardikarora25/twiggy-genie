"""Evaluator checks actual state rather than model text alone."""
from scripts.eval_live import check_case, report, select_ids


def test_selection_and_state_checks():
    assert select_ids('1-3') == [1, 2, 3]
    case = {'id': 1, 'profile': {'diet': 'veg'}, 'expect': {'diet_ok': True, 'no_allergen': 'peanut', 'max_total': 300}}
    dish = {'D1': {'veg_type': 'veg', 'jain_friendly': False, 'allergens': ['peanut']}}
    cart = {'lines': [{'dish_id': 'D1'}], 'totals': {'total_paise': 10000}}
    checks, failures = check_case(case, {'reply': 'Ready'}, [], cart, [], dish)
    assert checks['diet_ok'] and checks['max_total']
    assert failures == ['no_allergen']


def test_summary_counts_failures():
    row = {'id': 1, 'passed': False, 'failures': ['no_allergen'], 'call_count': 2, 'attempts': 1,
           'latency_seconds': 4, 'estimated_paid_usd': .001,
           'usage': {'input_tokens': 100, 'output_tokens': 10, 'timeouts_retried': 0}}
    summary = report({'cases': {'1': {'attempts': [row]}}})
    assert summary['attempted'] == 1 and summary['tasks_with_violations'] == 1
    assert summary['constraint_violations'] == 1 and summary['average_tool_calls'] == 2
