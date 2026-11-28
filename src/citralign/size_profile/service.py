import numpy as np
from .contracts import grading_Scaling, grading_Support
from .derivations import grading_FEATURE_NAMES, grading_feature_facts, grading_signal_row, grading_scaled_inputs
from ..profile import grading_AREA_NAMES


def grading_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(grading_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def grading_learn_geometry(rows):
    matrix = grading_as_matrix(rows)
    grading_center = np.median(matrix, axis=0)
    grading_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    grading_width = grading_quantiles[1] - grading_quantiles[0]
    grading_degenerate = grading_width <= 1e-9
    return grading_Scaling(tuple(grading_center), tuple(np.where(grading_degenerate, 1., grading_width)),
                   tuple(name for name, grading_closed in zip(grading_FEATURE_NAMES, grading_degenerate, strict=True) if grading_closed), len(matrix))


def grading_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def grading_support_check(row, geometry, seen_areas):
    grading_standard = grading_to_standard(row.number, geometry)
    grading_raw_positions = grading_scaled_inputs(row.source_values)
    grading_reasons = []
    grading_novel = [grading_FEATURE_NAMES[i] for i, grading_position in enumerate(grading_raw_positions) if not -.18 <= grading_position <= 1.18]
    if grading_novel:
        grading_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        grading_reasons.append('AREA_WITHOUT_HISTORY')
    grading_columns = tuple(grading_FEATURE_NAMES[i] for i in np.argsort(-np.abs(grading_standard), kind='stable')[:3])
    grading_distance = float(np.max(np.abs(grading_standard)))
    if grading_distance > 4.2:
        grading_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return grading_Support(grading_distance, tuple(grading_reasons), tuple(grading_novel) or grading_columns)


def grading_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in grading_AREA_NAMES}


def grading_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import grading_FIELDS
    grading_origin = grading_signal_row(ticket)
    raw = grading_origin.source_values
    grading_positive = []
    grading_negative = []
    for grading_position, (field,grading_label,grading_lower,grading_upper) in enumerate(grading_FIELDS):
        grading_span = float(grading_upper)-float(grading_lower)
        grading_step = max(.01, grading_span*.04)
        grading_measure = raw[grading_position]
        grading_upper_perturbation = list(raw)
        grading_lower_perturbation = list(raw)
        grading_upper_perturbation[grading_position] = grading_measure + grading_step
        grading_lower_perturbation[grading_position] = max(0.,grading_measure-grading_step)
        grading_up = grading_signal_row(replace(ticket,readings=tuple(grading_upper_perturbation)))
        grading_down = grading_signal_row(replace(ticket,readings=tuple(grading_lower_perturbation)))
        grading_positive.append((field,grading_label,grading_measure,grading_upper_perturbation[grading_position],grading_up))
        grading_negative.append((field,grading_label,grading_measure,grading_lower_perturbation[grading_position],grading_down))
    grading_findings = []
    baseline = grading_to_standard(grading_origin.number,geometry)
    for grading_up,grading_down in zip(grading_positive,grading_negative,strict=True):
        grading_high_delta = grading_to_standard(grading_up[-1].number,geometry)-baseline
        grading_low_delta = grading_to_standard(grading_down[-1].number,geometry)-baseline
        grading_fields = tuple(grading_FEATURE_NAMES[grading_slot] for grading_slot,value in enumerate(grading_high_delta) if abs(value)>1e-8)
        grading_findings.append({'field':grading_up[0],'label':grading_up[1],'original':grading_up[2],'low':grading_down[3],'high':grading_up[3],
                         'lower_input':grading_down[-1].number,'upper_input':grading_up[-1].number,'affected':grading_fields,
                         'span_movement':float(np.linalg.norm(grading_high_delta-grading_low_delta))})
    return grading_findings


def grading_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = grading_to_standard(grading_as_matrix(samples),geometry)
    grading_violations = []
    for grading_slot, name in enumerate(grading_FEATURE_NAMES):
        grading_column = matrix[:,grading_slot]
        grading_center = float(np.median(grading_column))
        grading_deviations = np.abs(grading_column-grading_center)
        grading_violations.append({'feature':name,'max_robust_distance':float(np.max(grading_deviations)),
                           'beyond_training_width':int(np.count_nonzero(grading_deviations>1.)),
                           'same_center':int(np.count_nonzero(grading_deviations<1e-6))})
    return grading_violations
def grading_summarize_feature_flags(rows, geometry, observed_areas):
    items = [grading_support_check(row,geometry,observed_areas) for row in rows]
    grading_counters = {}
    for grading_item in items:
        for grading_column in grading_item.contributing:
            if grading_item.reasons:
                grading_counters[grading_column] = grading_counters.get(grading_column,0) + 1
    return {'review_columns':grading_counters,'observed':len(items),'accepted':sum(grading_item.accepted for grading_item in items),
            'out_of_support':sum(not grading_item.accepted for grading_item in items)}
