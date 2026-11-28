from collections import Counter
from .contracts import grading_Placement
from .rules import grading_judge, grading_demand_and_limits
from .solver import grading_ranking, grading_reconcile
from ..profile import grading_AREA_NAMES


def grading_build_plan(candidates, budget, excluded=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(grading_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    grading_remaining = budget
    quantities = Counter()
    placements = []
    grading_sequence = 0
    for grading_item in grading_ranking(candidates):
        if grading_item.reasons:
            grading_placement = grading_Placement(grading_item,'manual',0,None,grading_item.reasons)
        elif grading_item.area in scope:
            grading_placement = grading_Placement(grading_item,'held',0,None,('AREA_UNAVAILABLE',))
        elif grading_item.prediction < grading_item.cutoff:
            grading_placement = grading_Placement(grading_item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif grading_item.request > grading_remaining:
            grading_placement = grading_Placement(grading_item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            grading_sequence += 1
            grading_remaining -= grading_item.request
            quantities[grading_item.area] += grading_item.request
            grading_placement = grading_Placement(grading_item,'scheduled',grading_item.request,grading_sequence,('CAPACITY_RESERVED',))
        placements.append(grading_placement)
    return grading_reconcile(placements,budget,quantities)


def grading_affected(before, after):
    grading_previous = {grading_item.candidate.reference: grading_item for grading_item in before.queue}
    if set(grading_previous) != {grading_item.candidate.reference for grading_item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': grading_item.candidate.reference,'from': grading_previous[grading_item.candidate.reference].state,
             'to': grading_item.state, 'units_delta': grading_item.units-grading_previous[grading_item.candidate.reference].units}
            for grading_item in after.queue if grading_item.state != grading_previous[grading_item.candidate.reference].state or grading_item.units != grading_previous[grading_item.candidate.reference].units]


def grading_reserve_sensitivity(candidates, budget, scope):
    grading_pool = tuple(candidates)
    grading_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    grading_previous = None
    grading_output = []
    for grading_tests in grading_scenarios:
        grading_projected = grading_build_plan(grading_pool,grading_tests,scope)
        grading_totals = grading_projected.summary()
        grading_winner = {grading_job.candidate.reference for grading_job in grading_projected.queue if grading_job.state=='scheduled'}
        grading_output.append({'capacity':grading_tests,'used':grading_totals['used'],'remaining':grading_totals['remaining'],
                       'routed':sorted(grading_winner),'gained':sorted(grading_winner-grading_previous) if grading_previous is not None else [],
                       'lost':sorted(grading_previous-grading_winner) if grading_previous is not None else []})
        grading_previous = grading_winner
    return grading_output


def grading_availability_impact(candidates, budget):
    grading_frozen = tuple(candidates)
    grading_actual = grading_build_plan(grading_frozen,budget)
    grading_studies = []
    for area in grading_AREA_NAMES:
        grading_withheld = grading_build_plan(grading_frozen,budget,[area])
        grading_changes = grading_affected(grading_actual,grading_withheld)
        grading_studies.append({'area':area,'released':grading_actual.remaining-grading_withheld.remaining,
                        'affected':len(grading_changes),'released_from_area':dict(grading_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in grading_changes)})
    return grading_studies
