from dataclasses import replace
import numpy as np
import pytest
from citralign.fruit_knn.service import grading_fit,grading_paired,grading_local_sensitivity
from citralign.fruit_knn.diagnosis import grading_stable_slice,grading_error_band
from citralign.size_profile.service import grading_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    grading_result=grading_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert grading_result['passed'] and grading_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    grading_matured=tuple(grading_signal_row(row) for row in session.replay.fit.booked)
    assert grading_fit(grading_matured).describe()==session.model.describe()
    grading_modified=replace(grading_matured[0],target=1.-grading_matured[0].target if session.model.classification else grading_matured[0].target+4)
    assert grading_fit((grading_modified,)+grading_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=grading_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        grading_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    grading_base=session.model.predict(ticket.number)
    grading_facts=grading_local_sensitivity(session.model,ticket)
    grading_revised=list(ticket.number)
    grading_revised[0]+=.04
    assert grading_facts[0]['difference']==pytest.approx(session.model.predict(grading_revised)-grading_base,abs=1e-8)
    assert len(grading_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(grading_signal_row(row) for row in session.replay.fit.booked)
    grading_actual=grading_error_band(session.model,rows)
    grading_comparison=[abs(grading_estimate-row.target) for grading_estimate,row in grading_paired(session.model,rows) if not row.censored]
    assert grading_actual['count']==len(grading_comparison)
    assert grading_actual['maximum']==max(grading_comparison)


def test_grouped_effects_match_raw_training(session):
    from citralign.fruit_knn.service import grading_grouped_fit_effects
    grading_groups=grading_grouped_fit_effects(session.model,session.training)
    expected=sum(not grading_record.censored for grading_record in session.training)
    assert sum(grading_group['votes'] for grading_group in grading_groups)==expected
    for grading_group in grading_groups:
        assert grading_group['prediction_min']<=grading_group['prediction_max']
        assert grading_group['underestimate_count']+grading_group['overestimate_count']<=grading_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from citralign.fruit_knn.service import grading_measurement_uncertainty
    from citralign.size_profile.service import grading_perturbation_paths
    grading_paths=grading_perturbation_paths(session.replay.live[0],session.geometry)
    grading_reported=grading_measurement_uncertainty(session.model,grading_paths)
    for grading_item,expected in zip(grading_reported,grading_paths,strict=True):
        grading_estimate=session.model.predict(expected['upper_input'])
        assert grading_item['forecast_at_high']==pytest.approx(grading_estimate,abs=1e-8)
        assert grading_item['forecast_at_high']-grading_item['forecast_at_low']==grading_item['marginal_difference']
    assert not grading_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from citralign.fruit_knn.service import grading_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    grading_facts=grading_attribution_breakdown(session.model,row)
    grading_magnitudes=[abs(grading_item['difference']) for grading_item in grading_facts]
    assert grading_magnitudes==sorted(grading_magnitudes,reverse=True)
    expected=1 if any(grading_magnitudes) else 0
    assert sum(row['share'] for row in grading_facts)==pytest.approx(expected)
