from dataclasses import replace
import pytest
from citralign.size_repick.service import grading_build_plan,grading_affected,grading_demand_and_limits
from citralign.profile import grading_BASE_CAPACITY,grading_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=grading_build_plan(session.candidates,grading_BASE_CAPACITY)
    grading_used=sum(grading_entry.units for grading_entry in plan.queue)
    assert grading_used>0
    assert grading_used+plan.remaining==grading_BASE_CAPACITY
    assert grading_used==sum(value for _,value in plan.area_usage)
    assert all(grading_entry.units in (0,grading_entry.candidate.request) for grading_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    grading_result=grading_build_plan(session.candidates,0)
    assert grading_result.remaining==0 and grading_result.summary()['used']==0
    assert 'scheduled' not in grading_result.summary()['states']
    assert grading_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    grading_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    grading_item=grading_build_plan([grading_force],0,[grading_force.area]).queue[0]
    assert grading_item.state=='manual'
    assert grading_item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=grading_AREA_NAMES[0]
    grading_narrow=grading_build_plan(session.candidates,grading_BASE_CAPACITY,[area])
    assert 'held' in grading_narrow.summary()['states']
    assert all(grading_entry.candidate.area!=area for grading_entry in grading_narrow.queue if grading_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    grading_standard=grading_build_plan(session.candidates,grading_BASE_CAPACITY)
    grading_reversed_result=grading_build_plan(reversed(session.candidates),grading_BASE_CAPACITY)
    assert grading_standard==grading_reversed_result
    assert grading_affected(grading_standard,grading_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for grading_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            grading_build_plan(session.candidates,grading_bad)
    with pytest.raises(ValueError,match='分区'):
        grading_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    grading_checked=[grading_demand_and_limits(grading_item.readings,10.,(3.,18.)) for grading_item in session.replay.live]
    assert all(request>0 and grading_deadline>0 for request,grading_deadline,_,_,_ in grading_checked)
    assert any(grading_reasons for _,_,_,_,grading_reasons in grading_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from citralign.size_repick.service import grading_reserve_sensitivity
    grading_checkpoints=grading_reserve_sensitivity(session.candidates,grading_BASE_CAPACITY,())
    assert grading_checkpoints[0]['capacity']==0 and grading_checkpoints[0]['routed']==[]
    for before,after in zip(grading_checkpoints,grading_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from citralign.size_repick.service import grading_availability_impact
    grading_default=grading_build_plan(session.candidates,grading_BASE_CAPACITY)
    for grading_result in grading_availability_impact(session.candidates,grading_BASE_CAPACITY):
        assert grading_result['released_from_area']==dict(grading_default.area_usage)[grading_result['area']]
        after=grading_build_plan(session.candidates,grading_BASE_CAPACITY,[grading_result['area']])
        assert grading_result['released']==grading_default.remaining-after.remaining
        assert grading_result['affected']==len(grading_affected(grading_default,after))
