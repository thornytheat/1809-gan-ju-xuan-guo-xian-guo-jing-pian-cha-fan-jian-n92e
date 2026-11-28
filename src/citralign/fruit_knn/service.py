from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import grading_Fitted
from .estimator import train
from ..profile import grading_ALGORITHM,grading_CLASSIFICATION
from ..size_profile.service import grading_as_matrix, grading_FEATURE_NAMES


def grading_fit(signals):
    grading_pool = tuple(signals)
    if len({row.reference for row in grading_pool})!=len(grading_pool):
        raise ValueError('训练存在重复单据')
    grading_matured = [r for r in grading_pool if r.target is not None and (grading_ALGORITHM=='survival' or not r.censored)]
    if len(grading_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = grading_as_matrix(grading_matured)
    y = np.asarray([row.target for row in grading_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if grading_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in grading_matured],dtype=bool)
    if grading_CLASSIFICATION and len(set(y))==1:
        grading_rate = float((y.sum()+1)/(len(y)+2))
        grading_callback = lambda matrix: np.full(len(matrix),grading_rate)
        grading_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':grading_rate}
    else:
        grading_callback,grading_parameters = train(x,y,censored)
    grading_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return grading_Fitted(grading_ALGORITHM,grading_callback,{**grading_parameters,'fit_sha256':grading_signature},len(grading_FEATURE_NAMES),grading_CLASSIFICATION,len(x))


def grading_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    grading_forecasts = model.batch(grading_as_matrix(rows))
    return tuple((float(grading_estimate),row) for grading_estimate,row in zip(grading_forecasts,rows,strict=True))


def grading_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    grading_origin = row.vector()
    grading_patterns = np.repeat(grading_origin[None,:],len(grading_origin),axis=0)
    grading_locations = np.arange(len(grading_origin))
    grading_patterns[grading_locations,grading_locations]+=delta
    prediction = model.predict(grading_origin)
    grading_change = model.batch(grading_patterns)-prediction
    return [{'feature':name,'difference':round(float(grading_effect),8),'change':delta}
            for name,grading_effect in zip(grading_FEATURE_NAMES,grading_change,strict=True)]


def grading_measurement_uncertainty(model, measurements):
    from .contracts import grading_Fitted
    grading_variants = tuple(measurements)
    if not grading_variants:
        return []
    grading_alternatives = []
    for grading_probe in grading_variants:
        grading_alternatives += [grading_probe['lower_input'],grading_probe['upper_input']]
    forecast = model.batch(grading_alternatives)
    grading_summary = []
    for grading_position,grading_probe in enumerate(grading_variants):
        low,high = forecast[2*grading_position:2*grading_position+2]
        grading_center = {key:grading_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        grading_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        grading_summary.append(grading_center)
    return grading_summary


def grading_grouped_fit_effects(model, samples):
    from collections import defaultdict
    grading_observations = grading_paired(model,[grading_item for grading_item in samples if not grading_item.censored and grading_item.target is not None])
    grading_lanes = defaultdict(list)
    for grading_projection,grading_point in grading_observations:
        grading_lanes[grading_point.area].append((grading_projection,grading_point.target))
    grading_evidence = []
    for grading_district,pairs in sorted(grading_lanes.items()):
        grading_predictions, grading_actual = np.asarray(pairs).T
        grading_evidence.append({'district':grading_district,'votes':len(pairs),'residual_mean':float(np.mean(grading_actual-grading_predictions)),
                         'prediction_min':float(grading_predictions.min()),'prediction_max':float(grading_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(grading_predictions>grading_actual)),
                         'underestimate_count':int(np.count_nonzero(grading_predictions<grading_actual))})
    return grading_evidence
def grading_attribution_breakdown(model,signal):
    grading_measures = sorted(grading_local_sensitivity(model,signal),key=lambda grading_item:(-abs(grading_item['difference']),grading_item['feature']))
    grading_total = sum(abs(grading_item['difference']) for grading_item in grading_measures)
    return [{**grading_score,'share':abs(grading_score['difference'])/grading_total if grading_total else 0.} for grading_score in grading_measures]


def grading_scored_revisions(model,records):
    grading_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':grading_score,
             'mature':row.target is not None,'censored':row.censored} for grading_score,row in grading_paired(model,grading_features)]

def grading_low_high_accounts(model, data):
    grading_result = list(grading_paired(model,data))
    if not grading_result:
        return {'smallest':None,'largest':None,'n':0}
    grading_sorted_results = sorted(grading_result,key=lambda grading_item:(grading_item[0],grading_item[1].reference))
    grading_edges = grading_sorted_results[0], grading_sorted_results[-1]
    return {'smallest':{'forecast':grading_edges[0][0],'ref':grading_edges[0][1].reference},
            'largest':{'forecast':grading_edges[1][0],'ref':grading_edges[1][1].reference},'n':len(grading_result)}
