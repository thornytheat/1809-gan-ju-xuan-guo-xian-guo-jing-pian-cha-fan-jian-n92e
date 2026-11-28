from dataclasses import replace
from datetime import timedelta
from citralign.orchards_at_cut.service import grading_for_decision, grading_revision_chain,grading_embargo_audit
from citralign.orchards_at_cut.timeline import grading_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    grading_original=session.replay.fit.booked[0]
    grading_future=replace(grading_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    grading_second=grading_for_decision(session.source.rows+(grading_future,),session.clock)
    assert grading_second.fit.booked==session.replay.fit.booked
    assert grading_second.calibration.booked==session.replay.calibration.booked
    assert grading_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    grading_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(grading_groups[i].isdisjoint(grading_groups[j]) for i in range(len(grading_groups)) for j in range(i+1,len(grading_groups)))
    assert sum(map(len,grading_groups))==grading_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    grading_delays=[grading_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,grading_reason in window.excluded]
    assert 'LATE_DELIVERY' in grading_delays
    assert 'EMBARGO' in grading_delays
    assert 'LABEL_NOT_MATURE' in grading_delays


def test_revision_chain_marks_future_unavailable(session):
    grading_original=next(row for row in session.replay.live if row.revision>1)
    grading_history=grading_revision_chain(session.source.rows,grading_original.reference,session.clock.scored)
    assert [row['state'] for row in grading_history]==['已替代','使用中','未到达']
    assert grading_history[1]['revision']==grading_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    grading_reversed_replay=grading_for_decision(reversed(session.source.rows),session.clock)
    assert grading_reversed_replay.fit.booked==session.replay.fit.booked
    assert grading_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    grading_record=session.replay.live[0]
    grading_later=replace(grading_record,received=session.clock.scored+timedelta(minutes=1))
    assert not grading_visible_versions([grading_later],session.clock.scored)
    assert grading_visible_versions([grading_record],session.clock.scored)==(grading_record,)


def test_clock_reconciles_every_stored_revision(session):
    from citralign.orchards_at_cut.service import grading_clock_diagnostics
    grading_total=grading_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert grading_total['total']==len(session.source.rows)
    assert grading_total['by_status']['FUTURE']>=1
    assert grading_total['by_status']['SUPERSEDED']>=1
    assert grading_total['queued']==len(session.replay.live)
    assert grading_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from citralign.orchards_at_cut.service import grading_cutoff_comparison
    ticket=next(grading_item for grading_item in session.replay.live if grading_item.revision==2)
    grading_result=grading_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert grading_result['before'] is None
    assert grading_result['after']['revision']==2
    assert grading_result['changed']
    grading_same=grading_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert grading_same['before']==grading_same['after']
    assert not grading_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from citralign.orchards_at_cut.contracts import grading_Window
    from citralign.orchards_at_cut.timeline import grading_drop_overlaps
    grading_record=session.replay.calibration.booked[0]
    window=grading_Window('later',(session.clock.fit_end,session.clock.calibration_end),(grading_record,),())
    after=grading_drop_overlaps(window,{grading_record.reference})
    assert after.count()==0
    assert after.excluded==((grading_record.reference,'ALREADY_SEEN'),)
