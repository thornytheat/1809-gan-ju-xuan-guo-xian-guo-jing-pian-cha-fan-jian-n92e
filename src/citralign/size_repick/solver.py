from collections import Counter, defaultdict, deque
from .contracts import grading_Placement, grading_Plan
from ..profile import grading_AREA_NAMES

def grading_ranking(items):
    items = tuple(items)
    """Within each area schedule largest repeatability problems first, then merge bands."""
    grading_groups = defaultdict(list)
    for grading_item in items:
        grading_groups[grading_item.area].append(grading_item)
    for grading_group in grading_groups.values():
        grading_group.sort(key=lambda grading_item: (bool(grading_item.reasons),-grading_item.priority,grading_item.reference))
    grading_rank = {grading_item.reference: grading_position for grading_group in grading_groups.values() for grading_position,grading_item in enumerate(grading_group)}
    return sorted(items,key=lambda grading_item:(bool(grading_item.reasons),grading_rank[grading_item.reference],-grading_item.priority,grading_item.reference))


def grading_reconcile(placements, budget, quantities):
    grading_booked = sum(grading_item.units for grading_item in placements)
    grading_identifiers = {grading_item.candidate.reference for grading_item in placements}
    if len(grading_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if grading_booked != sum(quantities.values()) or not 0 <= grading_booked <= budget:
        raise ValueError('方案容量不守恒')
    for grading_item in placements:
        if (grading_item.state == 'scheduled') != (grading_item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if grading_item.units and grading_item.units != grading_item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return grading_Plan(budget, budget-grading_booked, tuple(placements), tuple((area, quantities[area]) for area in grading_AREA_NAMES))
