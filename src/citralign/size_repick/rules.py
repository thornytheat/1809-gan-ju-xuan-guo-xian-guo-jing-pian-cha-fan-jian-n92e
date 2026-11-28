from math import ceil, isfinite
from .contracts import grading_Candidate
from ..size_profile.service import grading_feature_facts, grading_scaled_inputs


def grading_demand_and_limits(readings, prediction, band):
    grading_diameter, grading_roller_gap, grading_feed_rate, grading_speed_gap = grading_scaled_inputs(readings)
    grading_expected_citralign = prediction
    grading_requested_citralign = 5+grading_expected_citralign*.25+9*grading_feed_rate
    grading_deadline_citralign = ceil(17+32*grading_diameter+9*grading_speed_gap)
    grading_cutoff_citralign = 15.00 + .06 * grading_diameter
    grading_priority_citralign = grading_expected_citralign + .33 * (band[1]-band[0]) + grading_speed_gap

    grading_reasons = []
    if grading_speed_gap>.84 and grading_roller_gap>.67:
        grading_reasons.append('VARIETY_ID_CONFLICT')
    if grading_diameter>.84 and grading_feed_rate>.74:
        grading_reasons.append('LINE_STOP_REVIEW')
    if grading_roller_gap>.90 and grading_feed_rate<.17:
        grading_reasons.append('ROLLER_GAUGE_CHECK')

    return (grading_requested_citralign, grading_deadline_citralign, grading_cutoff_citralign,
            grading_priority_citralign, tuple(grading_reasons))


def grading_judge(ticket, signal, mapping, support, model):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    band = mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, grading_deadline, threshold, grading_priority, grading_errors = grading_demand_and_limits(ticket.readings, prediction, band)
    grading_reasons = grading_errors + support.reasons
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        grading_reasons += ('CALIBRATION_REVIEW',)
    return grading_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(grading_priority,8), grading_reasons, threshold,
                     tuple(grading_feature_facts(ticket.readings)), grading_deadline, ticket.revision)
