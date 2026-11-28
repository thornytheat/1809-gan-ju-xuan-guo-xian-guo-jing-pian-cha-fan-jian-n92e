from dataclasses import replace
import numpy as np
import pytest
from citralign.size_profile.service import grading_signal_row,grading_learn_geometry,grading_as_matrix,grading_support_check,grading_feature_facts,grading_FEATURE_NAMES,grading_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    grading_position=grading_signal_row(session.replay.fit.booked[0])
    grading_shape=grading_learn_geometry([grading_position]*15)
    assert tuple(grading_shape.scales)==(1.,)*8
    assert set(grading_shape.constant)==set(grading_FEATURE_NAMES)
    assert np.array_equal(grading_to_standard(grading_position.number,grading_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=grading_signal_row(ticket)
    grading_facts=grading_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(grading_facts)==4
    assert [grading_fact['raw'] for grading_fact in grading_facts]==list(ticket.readings)
    assert grading_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=grading_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=grading_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert grading_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    grading_fit=[grading_signal_row(row) for row in session.replay.fit.booked]
    assert grading_learn_geometry(grading_fit)==session.geometry
    grading_extended=grading_learn_geometry(grading_fit+[replace(grading_fit[0],number=(9000.,)*8)]*len(grading_fit))
    assert grading_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=grading_signal_row(session.replay.live[0])
    grading_result=grading_support_check(row,session.geometry,set())
    assert not grading_result.accepted and 'AREA_WITHOUT_HISTORY' in grading_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        grading_as_matrix([])
    row=grading_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        grading_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from citralign.size_profile.service import grading_perturbation_paths
    ticket=session.replay.live[0]
    grading_details=grading_perturbation_paths(ticket,session.geometry)
    assert len(grading_details)==4
    assert tuple(row['original'] for row in grading_details)==ticket.readings
    for grading_index,grading_check in enumerate(grading_details):
        assert grading_check['upper_input'][grading_index]>grading_check['lower_input'][grading_index]
        assert grading_check['field'] in grading_check['affected']
        assert grading_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in grading_details)


def test_perturbation_reads_physical_lower_bound(session):
    from citralign.size_profile.service import grading_perturbation_paths
    grading_original=session.replay.live[0]
    grading_at_zero=replace(grading_original,readings=(0.,*grading_original.readings[1:]))
    grading_first=grading_perturbation_paths(grading_at_zero,session.geometry)[0]
    assert grading_first['low']==0.
    assert grading_first['low']==grading_first['original']<grading_first['high']
    assert grading_first['lower_input']==grading_signal_row(grading_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from citralign.size_profile.service import grading_feature_quality
    grading_roster=list(session.training)
    grading_standard=grading_feature_quality(grading_roster,session.geometry)
    grading_addition=replace(grading_roster[0],number=(1000.,)*8)
    grading_modified=grading_feature_quality(grading_roster+[grading_addition],session.geometry)
    assert all(grading_new['max_robust_distance']>grading_prior['max_robust_distance'] for grading_new,grading_prior in zip(grading_modified,grading_standard,strict=True))
    assert [row['feature'] for row in grading_standard]==list(grading_FEATURE_NAMES)
