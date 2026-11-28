from collections import Counter
from .contracts import grading_ShiftReport
from .buckets import grading_column_shift, grading_fit_breaks, grading_hist_counts, grading_psi
from ..size_profile.service import grading_FEATURE_NAMES, grading_support_check
from ..profile import grading_AREA_NAMES


def grading_watch(reference, present, geometry):
    grading_known = {row.area for row in reference}
    grading_outside = Counter(row.area for row in present if not grading_support_check(row, geometry, grading_known).accepted)
    grading_old_areas = Counter(row.area for row in reference)
    grading_new_areas = Counter(row.area for row in present)
    grading_buckets = [grading_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(grading_FEATURE_NAMES)]
    grading_risk = sum(grading_outside.values())
    grading_areas = tuple({'area': name, 'training': grading_old_areas[name], 'current': grading_new_areas[name], 'outside': grading_outside[name],
                   'share_delta': round(grading_new_areas[name]/max(1,len(present))-grading_old_areas[name]/max(1,len(reference)), 5)}
                  for name in grading_AREA_NAMES)
    grading_maximum = max(grading_entry.divergence for grading_entry in grading_buckets)
    if not present:
        grading_level = 'EMPTY'
    elif grading_risk/len(present) > .25:
        grading_level = 'HIGH_OOD'
    elif grading_maximum >= .25:
        grading_level = 'WATCH_SHIFT'
    else:
        grading_level = 'STABLE'
    return grading_ShiftReport(tuple(sorted(grading_buckets,key=lambda row: (-row.divergence, row.column))), grading_areas, grading_level, len(present), grading_risk)


def grading_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(grading_feature.public() for grading_feature in report.features[:take])


def grading_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    grading_evidence = []
    for area in grading_AREA_NAMES:
        grading_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not grading_previous or not current:
            grading_evidence.append({'area':area,'state':'NO_PAIR','source':len(grading_previous),'present':len(current),'variables':[]})
            continue
        grading_components = []
        for grading_column, name in enumerate(grading_FEATURE_NAMES):
            source = [row.number[grading_column] for row in grading_previous]
            grading_delivered = [row.number[grading_column] for row in current]
            grading_candidate = grading_column_shift(name,source,grading_delivered)
            grading_overall = next(grading_item for grading_item in report.features if grading_item.column==grading_candidate.column)
            grading_components.append({'feature':name,'conditional_psi':grading_candidate.divergence,
                               'global_psi':grading_overall.divergence,'excess':grading_candidate.divergence-grading_overall.divergence})
        grading_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(grading_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(grading_previous),'present':len(current),
                         'variables':sorted(grading_components,key=lambda grading_item:(-grading_item['conditional_psi'],grading_item['feature']))})
    return grading_evidence


def grading_isolate_mix(reference,present):
    grading_source_areas = Counter(grading_item.area for grading_item in reference)
    grading_current_areas = Counter(grading_item.area for grading_item in present)
    if not grading_source_areas or not grading_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    grading_n_old,grading_n_new = sum(grading_source_areas.values()),sum(grading_current_areas.values())
    grading_entries = []
    for area in grading_AREA_NAMES:
        grading_previous = grading_source_areas[area]/grading_n_old
        current = grading_current_areas[area]/grading_n_new
        grading_entries.append({'area':area,'before':grading_previous,'now':current,'distance':abs(current-grading_previous)})
    grading_dominant = max(grading_entries,key=lambda grading_item:(grading_item['distance'],grading_item['area']))
    return {'balance':sum(grading_item['distance'] for grading_item in grading_entries)/2,'focus':grading_dominant['area'],'rows':grading_entries}


def grading_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    grading_identified = []
    for grading_column, name in enumerate(grading_FEATURE_NAMES):
        grading_score = grading_column_shift(name,[row.number[grading_column] for row in baseline],[row.number[grading_column] for row in current])
        if grading_score.divergence>=threshold:
            grading_identified.append(grading_score.public())
    return sorted(grading_identified,key=lambda grading_item:(-grading_item['psi'],grading_item['feature']))
def grading_paired_historical_reasons(present,geometry,reference):
    grading_known = {grading_record.area for grading_record in reference}
    grading_suspect = [grading_support_check(grading_record,geometry,grading_known) for grading_record in present]
    counts = Counter(code for grading_finding in grading_suspect for code in grading_finding.reasons)
    return {'items':len(grading_suspect),'review':sum(not grading_finding.accepted for grading_finding in grading_suspect),
            'reasons':dict(counts),'furthest':max((grading_item.novelty for grading_item in grading_suspect),default=0.)}

def grading_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    grading_training = tuple(reference)
    grading_changes = grading_watch(grading_training,current,geometry)
    return [{'area':area,'alerts':grading_window_feedback(area,grading_training,current)} for area in grading_AREA_NAMES
            if any(grading_part['area']==area and grading_part['current']>=3 for grading_part in grading_changes.areas)]
