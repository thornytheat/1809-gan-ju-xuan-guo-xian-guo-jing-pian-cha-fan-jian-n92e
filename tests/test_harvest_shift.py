import math
from citralign.harvest_shift.service import grading_fit_breaks,grading_hist_counts,grading_psi,grading_watch,grading_largest_contributors
from citralign.size_profile.service import grading_signal_row


def test_constant_baseline_keeps_off_center_buckets():
    reference=[12.]*20
    cuts=grading_fit_breaks(reference)
    assert len(cuts)==2
    assert grading_hist_counts(reference,cuts).tolist()==[0,20,0]
    assert grading_hist_counts([11.,12.,15.],cuts).tolist()==[1,1,1]


def test_psi_empty_live_is_defined():
    assert grading_psi([0,15,5],[0,0,0])==0
    assert grading_psi([0,15,5],[0,15,5])==0


def test_psi_compares_known_distribution():
    expected=(8.5/10-1.5/10)*math.log(8.5/1.5)+(1.5/10-8.5/10)*math.log(1.5/8.5)
    assert math.isclose(grading_psi([1,8],[8,1]),expected)


def test_area_totals_are_reconciled(session):
    report=session.shift.public()
    assert sum(row['current'] for row in report['areas'])==report['live_count']
    assert sum(row['outside'] for row in report['areas'])==report['outside']
    assert all(sum(grading_entry['current_buckets'])==report['live_count'] for grading_entry in report['features'])


def test_missing_live_batch_does_not_raise_alarm(session):
    reference=[grading_signal_row(row) for row in session.replay.fit.booked]
    grading_empty=grading_watch(reference,(),session.geometry)
    assert grading_empty.level=='EMPTY' and grading_empty.reviewed==0
    assert all(value.divergence==0 for value in grading_empty.features)


def test_report_preserves_training_fences(session):
    reference=[grading_signal_row(row) for row in session.replay.fit.booked]
    grading_empty=grading_watch(reference,(),session.geometry)
    grading_full=grading_largest_contributors(session.shift,take=8)
    grading_limits={grading_entry.column:grading_entry.cuts for grading_entry in grading_empty.features}
    assert all(tuple(grading_entry['cuts'])==grading_limits[grading_entry['feature']] for grading_entry in grading_full)


def test_area_drill_down_preserves_only_same_work_area(session):
    from citralign.harvest_shift.service import grading_conditional_population
    reference=session.training
    live=tuple(session.live_signals.values())
    report=grading_conditional_population(session.shift,reference,live)
    assert sum(row['source'] for row in report)==len(reference)
    assert sum(row['present'] for row in report)==len(live)
    for grading_subset in report:
        assert len(grading_subset['variables'])==8
        for grading_variable in grading_subset['variables']:
            assert grading_variable['excess']==grading_variable['conditional_psi']-grading_variable['global_psi']


def test_composition_variation_has_exact_limit(session):
    from citralign.harvest_shift.service import grading_isolate_mix
    grading_full=session.training
    grading_left=grading_full[0].area
    grading_first=[grading_part for grading_part in grading_full if grading_part.area==grading_left]
    grading_rest=[grading_part for grading_part in grading_full if grading_part.area!=grading_left]
    assert grading_isolate_mix(grading_first,grading_rest)['balance']>0.999
    assert grading_isolate_mix(grading_first,grading_first)['balance']==0.
    assert grading_isolate_mix(grading_first,[])['focus'] is None


def test_reason_counters_match_ood_gate(session):
    from citralign.harvest_shift.service import grading_paired_historical_reasons
    live=tuple(session.live_signals.values())
    values=grading_paired_historical_reasons(live,session.geometry,session.training)
    expected=session.shift.abnormal
    assert values['items']==len(live) and values['review']==expected
    assert values['furthest']>1
    assert sum(values['reasons'].values())>=expected
