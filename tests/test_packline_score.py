from dataclasses import replace
import numpy as np
import pytest
from citralign.packline_score.service import grading_calibrate,grading_evaluate,grading_average_precision,grading_benchmark,grading_residual_radius
from citralign.packline_score.calibration import grading_stable_probability


def test_empty_calibration_signals_manual_review(session):
    grading_rule=grading_calibrate([],session.model.classification)
    assert grading_rule.status=='NO_LABELS' and grading_rule.count==0
    grading_result=grading_evaluate([],grading_rule,0.,session.model.classification)
    assert grading_result.model is None and grading_result.baseline is None and grading_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert grading_average_precision([(.9,0),(.2,0)]) is None
    assert grading_average_precision([(.9,1),(.2,0)])==1.
    assert grading_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=grading_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert grading_residual_radius([3,1,7,2,2])==7.
    assert grading_residual_radius([.5])==.5
    assert grading_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert grading_benchmark([1,1,100],False)==1
    assert grading_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        grading_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(grading_group['n'] for grading_group in row['strata'])==row['count']
    assert sum(grading_group['covered'] for grading_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    grading_anchor=next(iter(session.live_signals.values()))
    grading_pair=[(.9,replace(grading_anchor,target=1.,censored=True))]
    assert grading_evaluate(grading_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from citralign.packline_score.service import grading_audit_residuals
    grading_anchor=next(iter(session.live_signals.values()))
    grading_known=replace(grading_anchor,target=.8,censored=False)
    pairs=[(.5,grading_known),(.9,replace(grading_known,censored=True))]
    report=grading_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from citralign.packline_score.service import grading_reliability_points
    grading_anchor=next(iter(session.live_signals.values()))
    grading_given=[(p,replace(grading_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    grading_output=grading_reliability_points(grading_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in grading_output)==len(grading_given)
        assert grading_output[-1]['bounds']==[.8,1.]
        assert all(grading_item['predicted'] is None for grading_item in grading_output if grading_item['n']==0)
    else:
        assert grading_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from citralign.packline_score.service import grading_choose_operating_threshold
    grading_anchor=next(iter(session.live_signals.values()))
    grading_measured=[(.1,replace(grading_anchor,target=0.)),(.7,replace(grading_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        grading_choose_operating_threshold(grading_measured,session.calibration,missed_cost=0)
    grading_result=grading_choose_operating_threshold(grading_measured,session.calibration)
    if session.model.classification:
        grading_best=grading_result['minimum']
        assert grading_best['dispatch_loss']==min(grading_item['dispatch_loss'] for grading_item in grading_result['grid'])
    else:
        assert grading_result is None
