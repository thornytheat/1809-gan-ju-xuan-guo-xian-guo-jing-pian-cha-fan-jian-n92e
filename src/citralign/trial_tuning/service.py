from math import isfinite
from dataclasses import replace
from .contracts import grading_TUNABLE_FIELDS, grading_TRIAL_STEPS, grading_SAFETY_MARGIN, grading_TrialOption, grading_TrialAdvice
from .envelope import grading_OperatingEnvelope
from ..profile import grading_FIELDS
from ..size_profile.derivations import grading_signal_row

# 物理字段量程（与单据解析契约一致），试调值越界即不可推荐。
grading_FIELD_RANGES = {field: (float(lower), float(upper)) for field, _, lower, upper in grading_FIELDS}
# 测量扰动沿用特征模块的 4% 量程一档，作为两项读数的测量误差。
_PERTURB_SHARE = .04


def _perturb_step(field):
    lower, upper = grading_FIELD_RANGES[field]
    return max(.01, (upper - lower) * _PERTURB_SHARE)


def _trial_readings(base, roller_step, speed_step):
    readings = list(base)
    indices = {field: index for index, (field, *_rest) in enumerate(grading_FIELDS)}
    roller_index = indices['roller_gap']
    speed_index = indices['speed_gap']
    readings[roller_index] = base[roller_index] + roller_step * _perturb_step('roller_gap')
    readings[speed_index] = base[speed_index] + speed_step * _perturb_step('speed_gap')
    return tuple(readings)


def _measurement_corners(readings):
    """两项可调读数各自取测量误差上下界，叠加成四组角点组合。"""
    indices = {field: index for index, (field, *_rest) in enumerate(grading_FIELDS)}
    corners = []
    for roller_delta in (-_perturb_step('roller_gap'), _perturb_step('roller_gap')):
        for speed_delta in (-_perturb_step('speed_gap'), _perturb_step('speed_gap')):
            corner = list(readings)
            roller_index, speed_index = indices['roller_gap'], indices['speed_gap']
            corner[roller_index] = max(0., readings[roller_index] + roller_delta)
            corner[speed_index] = max(0., readings[speed_index] + speed_delta)
            corners.append(tuple(corner))
    return tuple(corners)


def _within_physical_ranges(readings):
    for (field, _label, _lower, _upper), value in zip(grading_FIELDS, readings, strict=True):
        low, high = grading_FIELD_RANGES[field]
        if not low - 1e-9 <= value <= high + 1e-9:
            return False
    return True


def _evaluate_option(ticket, roller_step, speed_step, model, mapping, envelope, cutoff):
    base = ticket.readings
    adjusted = _trial_readings(base, roller_step, speed_step)
    reasons = []
    in_range = _within_physical_ranges(adjusted)
    if not in_range:
        reasons.append('TRIAL_OUTSIDE_READING_RANGE')
    in_envelope = envelope.contains_readings(adjusted)
    if not in_envelope:
        reasons.append('PAIR_OUTSIDE_STATION_HISTORY')
    signals = grading_signal_row(replace(ticket, readings=adjusted))
    center_raw = model.predict(signals.number)
    expected = mapping.apply(center_raw)
    if not isfinite(expected):
        raise ValueError('试调预测应为有限值')
    corner_rows = tuple(grading_signal_row(replace(ticket, readings=corner)) for corner in _measurement_corners(adjusted))
    corner_forecast = model.batch(tuple(row.number for row in corner_rows))
    # 预测区间半径（校准残差）叠加两项测量误差传播后的最坏上界。
    worst_case = float(max(mapping.apply(raw) for raw in corner_forecast)) + mapping.radius
    margin = cutoff - worst_case
    if margin < grading_SAFETY_MARGIN:
        reasons.append('WORST_CASE_CROSSES_REPICK_LINE')
    indices = {field: index for index, (field, *_rest) in enumerate(grading_FIELDS)}
    return grading_TrialOption(roller_step, speed_step,
                      adjusted[indices['roller_gap']], adjusted[indices['speed_gap']],
                      round(expected, 8), round(worst_case, 8), round(margin, 8),
                      in_envelope, tuple(reasons))


def grading_trial_advice(ticket, model, mapping, training_rows, cutoff):
    """对一张待办单据给出滚筒间距与皮带速度偏差的小幅试调建议。

    迟到记录已在时间窗回放阶段排除，不会进入训练、校准与本判断；本函数只读，
    不改动原始读数与已签发排班，相同输入必然得到相同建议。
    """
    if not grading_TUNABLE_FIELDS == ('roller_gap', 'speed_gap'):
        raise ValueError('试调字段配置错误')
    envelope = grading_OperatingEnvelope.from_training(training_rows, ticket.area)
    options = tuple(_evaluate_option(ticket, roller_step, speed_step, model, mapping, envelope, cutoff)
                    for roller_step in grading_TRIAL_STEPS for speed_step in grading_TRIAL_STEPS)
    current = next(option for option in options if option.roller_step == 0 and option.speed_step == 0)
    safe = [option for option in options if option.recommended]
    if current.recommended:
        recommendation = current
        note = '当前设定已含安全余量，无需停机试调。'
    elif safe:
        # 优先小幅试调（少停机），同幅度下选择最坏情形余量更大的组合。
        recommendation = sorted(safe, key=lambda option: (option.adjustment, -option.margin,
                                                   option.roller_step, option.speed_step))[0]
        note = '建议按最小试调幅度执行，并在复测后再决定是否继续调整。'
    else:
        recommendation = None
        note = '试调网格内没有满足历史工况与安全余量的组合，转人工复核，不建议试调。'
    return grading_TrialAdvice(ticket.reference, cutoff, current, tuple(options), recommendation, note)
