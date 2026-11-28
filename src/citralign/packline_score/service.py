from collections import defaultdict
from statistics import mean, median
from .calibration import grading_calibrate, grading_residual_radius
from .contracts import grading_Validation


def grading_benchmark(labels, classification):
    grading_settled = [grading_label for grading_label in labels if grading_label is not None]
    if not grading_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(grading_settled) if classification else median(grading_settled)


def grading_average_precision(points):
    grading_total = sum(grading_actual == 1 for _, grading_actual in points)
    if not grading_total:
        return None
    grading_buckets = defaultdict(list)
    for grading_estimate, grading_actual in points:
        grading_buckets[grading_estimate].append(grading_actual)
    grading_considered = grading_retrieved = 0
    grading_result = 0.0
    for grading_score in sorted(grading_buckets, reverse=True):
        grading_group = grading_buckets[grading_score]
        grading_hits = int(sum(grading_group))
        grading_retrieved += grading_hits
        grading_considered += len(grading_group)
        grading_result += grading_hits / grading_total * grading_retrieved / grading_considered
    return grading_result


def grading_evaluate(pairs, mapping, baseline, classification):
    grading_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        grading_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        grading_by_area[row.area].append((grading_estimate, row.target, low <= row.target <= high))
    rows = [grading_record for grading_group in grading_by_area.values() for grading_record in grading_group]
    grading_loss = lambda guess, grading_actual: (guess-grading_actual)**2 if classification else abs(guess-grading_actual)
    grading_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(grading_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(grading_covered for _, _, grading_covered in records)} for area, records in sorted(grading_by_area.items()))
    return grading_Validation('Brier' if classification else 'MAE',
                      mean(grading_loss(grading_estimate, grading_actual) for grading_estimate, grading_actual, _ in rows) if rows else None,
                      mean(grading_loss(baseline, grading_actual) for _, grading_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(grading_overlap for _, _, grading_overlap in rows),
                      grading_average_precision([(e,y) for e,y,_ in rows]) if classification else None, grading_strata)


def grading_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(grading_score)-row.target,row.area) for grading_score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    grading_buckets = []
    for area in sorted({name for _,name in residuals}):
        grading_signed = [grading_error for grading_error,name in residuals if name==area]
        grading_inside = sum(abs(grading_error)<=calibration.radius+1e-12 for grading_error in grading_signed)
        grading_buckets.append({'area':area,'observed':len(grading_signed),'bias':mean(grading_signed),
                        'covered':grading_inside,'overestimate':sum(grading_error>0 for grading_error in grading_signed),
                        'underestimate':sum(grading_error<0 for grading_error in grading_signed)})
    grading_global_error = [grading_error for grading_error,_ in residuals]
    return {'median':median(grading_global_error),'bias':mean(grading_global_error),'bands':grading_buckets,
            'coverage':sum(row['covered'] for row in grading_buckets)/len(grading_global_error)}


def grading_reliability_points(pairs,mapping):
    grading_effective = [(mapping.apply(grading_score),row.target) for grading_score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    grading_bins = [[] for _ in range(5)]
    for grading_projection,grading_actual in grading_effective:
        grading_bins[min(4,int(grading_projection*5))].append((grading_projection,grading_actual))
    grading_reliability = []
    for grading_index,points in enumerate(grading_bins):
        if points:
            grading_avg_pred = mean(prediction for prediction,_ in points)
            grading_rate = mean(grading_actual for _,grading_actual in points)
        else:
            grading_avg_pred = grading_rate = None
        grading_reliability.append({'bin':grading_index,'bounds':[grading_index/5,(grading_index+1)/5],'n':len(points),
                            'predicted':grading_avg_pred,'observed':grading_rate,
                            'gap':abs(grading_avg_pred-grading_rate) if points else None})
    return grading_reliability
def grading_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(grading_score),grading_point.target) for grading_score,grading_point in pairs if not grading_point.censored and grading_point.target is not None]
    if len({grading_label for _,grading_label in labels})<2:
        return None
    grading_cases = []
    for grading_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        grading_missed = sum(grading_score<grading_level and grading_observed==1 for grading_score,grading_observed in labels)
        grading_unnecessary = sum(grading_score>=grading_level and grading_observed==0 for grading_score,grading_observed in labels)
        grading_cases.append({'threshold':grading_level,'missed':grading_missed,'unnecessary':grading_unnecessary,
                      'dispatch_loss':missed_cost*grading_missed+false_cost*grading_unnecessary})
    return {'minimum':min(grading_cases,key=lambda grading_item:(grading_item['dispatch_loss'],grading_item['missed'],grading_item['threshold'])),'grid':grading_cases}
