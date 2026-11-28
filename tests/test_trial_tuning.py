from dataclasses import replace
import pytest
from citralign.trial_tuning.service import (
    grading_trial_advice, _trial_readings, _measurement_corners, _perturb_step,
    _evaluate_option, _within_physical_ranges,
)
from citralign.trial_tuning.envelope import grading_OperatingEnvelope, _convex_hull, _inside_polygon
from citralign.trial_tuning.contracts import grading_TRIAL_STEPS, grading_SAFETY_MARGIN
from citralign.size_profile.derivations import grading_signal_row


def _synthetic_ticket(session, reference, readings):
    base = session.replay.fit.booked[0]
    return replace(base, reference=reference, readings=tuple(readings), outcome=None, resolved=None)


def test_grid_covers_two_knobs_with_small_steps(session):
    ticket = next(iter(session.by_reference.values()))
    advice = grading_trial_advice(ticket, session.model, session.calibration, session.replay.fit.booked, 16.0)
    assert len(advice.options) == len(grading_TRIAL_STEPS) ** 2
    assert {(o.roller_step, o.speed_step) for o in advice.options} == {
        (r, s) for r in grading_TRIAL_STEPS for s in grading_TRIAL_STEPS}
    current = advice.current
    assert (current.roller_step, current.speed_step) == (0, 0)
    # 小幅试调：单档等于 4% 量程，两档不超过 8% 量程。
    assert _perturb_step('roller_gap') == pytest.approx(1.2)
    assert _perturb_step('speed_gap') == pytest.approx(0.8)
    moved = _trial_readings(ticket.readings, -2, 1)
    assert moved[1] == pytest.approx(ticket.readings[1] - 2.4)
    assert moved[3] == pytest.approx(ticket.readings[3] + 0.8)
    # 未参与试调的两项读数保持不变。
    assert moved[0] == ticket.readings[0] and moved[2] == ticket.readings[2]


def test_cross_line_ticket_gets_no_recommendation(session):
    # 样本数据中的待办单预测均显著高于返拣线，网格内不应出现“带病推荐”。
    for candidate in session.candidates:
        advice = session.trial_advice(candidate.reference)
        assert advice.reference == candidate.reference
        assert advice.current.reasons
        assert advice.recommendation is None
        assert '不建议试调' in advice.note
        for option in advice.options:
            assert option.recommended == (not option.reasons)
            if option.reasons:
                assert not (option.margin >= grading_SAFETY_MARGIN
                            and option.within_envelope
                            and 'TRIAL_OUTSIDE_READING_RANGE' not in option.reasons)


def test_safe_current_setting_is_recommended_without_stopping(session):
    base = next(row for row in session.replay.fit.booked if row.area == '小果工位')
    ticket = _synthetic_ticket(session, 'CIT-TRIAL-SAFE', base.readings)
    advice = grading_trial_advice(ticket, session.model, session.calibration, session.replay.fit.booked, cutoff=99.0)
    assert advice.recommendation is advice.current
    assert advice.recommendation.roller_step == 0 and advice.recommendation.speed_step == 0
    assert advice.recommendation.margin >= grading_SAFETY_MARGIN


def test_recommendation_prefers_smallest_adjustment(session):
    # 构造一组可控的线性模型：只对滚筒间距敏感，半径为零，使安全余量完全可预测。
    class grading_LinearModel:
        input_width = 8
        classification = False

        def predict(self, number):
            return 10.0 + 30.0 * number[1]

        def batch(self, matrix):
            import numpy as np
            return np.asarray([self.predict(row) for row in matrix], dtype=float)

    class grading_ZeroRadius:
        radius = 0.0

        def apply(self, forecast):
            return float(forecast)

    base = next(row for row in session.replay.fit.booked if row.area == '小果工位')
    ticket = _synthetic_ticket(session, 'CIT-TRIAL-LINEAR', base.readings)
    baseline = grading_trial_advice(ticket, grading_LinearModel(), grading_ZeroRadius(),
                                    session.replay.fit.booked, 99.0)
    # 截止线比当前最坏情形仅低 0.55：一档试调即可回到安全余量内。
    cutoff = baseline.current.worst_case - 0.55
    advice = grading_trial_advice(ticket, grading_LinearModel(), grading_ZeroRadius(),
                                  session.replay.fit.booked, cutoff)
    safe = [option for option in advice.options if option.recommended]
    assert safe and advice.recommendation is not None
    chosen = advice.recommendation
    assert chosen.adjustment == min(option.adjustment for option in safe)
    better = [option for option in safe if option.adjustment == chosen.adjustment]
    assert chosen.margin == max(option.margin for option in better)
    assert chosen.margin >= grading_SAFETY_MARGIN
    # 当前设定仍跨线，因此推荐的不是“维持”。
    assert (chosen.roller_step, chosen.speed_step) != (0, 0)


def test_pair_outside_station_history_is_vetoed(session):
    base = next(row for row in session.replay.fit.booked if row.area == '小果工位')
    ticket = _synthetic_ticket(session, 'CIT-TRIAL-NOVEL',
                               (base.readings[0], 31.0, base.readings[2], 19.0))
    advice = grading_trial_advice(ticket, session.model, session.calibration, session.replay.fit.booked, 99.0)
    assert not advice.current.within_envelope
    assert 'PAIR_OUTSIDE_STATION_HISTORY' in advice.current.reasons
    # 各自常见但搭配越界的组合同样不予推荐。
    for option in advice.options:
        if not option.within_envelope:
            assert not option.recommended
            assert 'PAIR_OUTSIDE_STATION_HISTORY' in option.reasons


def test_physical_range_violation_is_vetoed(session):
    base = next(row for row in session.replay.fit.booked if row.area == '小果工位')
    ticket = _synthetic_ticket(session, 'CIT-TRIAL-LOW', (2.0, 2.5, 10.0, 1.0))
    advice = grading_trial_advice(ticket, session.model, session.calibration, session.replay.fit.booked, 99.0)
    option = next(o for o in advice.options if o.roller_step == -2 and o.speed_step == 0)
    assert option.roller_gap < 2.0
    assert 'TRIAL_OUTSIDE_READING_RANGE' in option.reasons
    assert not option.recommended
    assert _within_physical_ranges(ticket.readings)


def test_worst_case_stacks_both_measurement_errors_and_interval(session):
    ticket = next(iter(session.by_reference.values()))
    envelope = grading_OperatingEnvelope.from_training(session.replay.fit.booked, ticket.area)
    cutoff = 99.0
    option = _evaluate_option(ticket, 0, 0, session.model, session.calibration, envelope, cutoff)
    corners = _measurement_corners(ticket.readings)
    assert len(corners) == 4
    # 四个角点 = 两项可调读数各自的误差上下界叠加，其余读数不动。
    for corner in corners:
        assert corner[0] == ticket.readings[0] and corner[2] == ticket.readings[2]
    upper = max(session.calibration.apply(session.model.predict(grading_signal_row(
        replace(ticket, readings=corner)).number)) for corner in corners)
    assert option.worst_case == pytest.approx(upper + session.calibration.radius, abs=1e-6)
    assert option.margin == pytest.approx(cutoff - option.worst_case, abs=1e-6)


def test_advice_is_deterministic_and_read_only(session):
    ticket = next(iter(session.by_reference.values()))
    before_readings = ticket.readings
    first = grading_trial_advice(ticket, session.model, session.calibration,
                                 session.replay.fit.booked, 16.0).public()
    second = grading_trial_advice(ticket, session.model, session.calibration,
                                  session.replay.fit.booked, 16.0).public()
    assert first == second
    assert ticket.readings == before_readings
    # 试调判断为只读：不改变候选单与原始读数，且相同输入重算结果一致。
    candidate = next(item for item in session.candidates if item.reference == ticket.reference)
    assert candidate.public()
    assert session.trial_advice(ticket.reference).public() == grading_trial_advice(
        ticket, session.model, session.calibration, session.replay.fit.booked, candidate.cutoff).public()


def test_late_record_never_reaches_trial_judgement(session):
    # CIT-00013 为迟到交付：在入账截止后才可见，不进入任何时间窗。
    late_reference = 'CIT-00013'
    window_keys = session.replay.fit.row_keys() | session.replay.calibration.row_keys() | session.replay.audit.row_keys()
    assert late_reference not in window_keys
    late_row = next(row for row in session.source.rows if row.reference == late_reference)
    assert all(late_reference != ticket.reference for ticket in session.replay.live)
    envelope = grading_OperatingEnvelope.from_training(session.replay.fit.booked, late_row.area)
    trained_pairs = {(round(r.readings[1], 6), round(r.readings[3], 6))
                     for r in session.replay.fit.booked if r.area == late_row.area}
    assert (round(late_row.readings[1], 6), round(late_row.readings[3], 6)) not in trained_pairs
    # 迟到单据不会凭空生成试调建议。
    with pytest.raises(KeyError):
        session.trial_advice(late_reference)
    assert envelope is not None


def test_envelope_convex_hull_contains_training_points():
    points = ((0, 0), (4, 0), (4, 4), (0, 4), (2, 2), (4, 0))
    hull = _convex_hull(points)
    assert set(hull) == {(0, 0), (4, 0), (4, 4), (0, 4)}
    assert _inside_polygon((2, 2), hull)
    assert _inside_polygon((0, 0), hull)
    assert not _inside_polygon((5, 2), hull)
    # 与生产代码使用同一套整数放大坐标，避免量纲不一致。
    from citralign.trial_tuning.envelope import grading_COORD_SCALE
    scaled_hull = tuple((x * grading_COORD_SCALE, y * grading_COORD_SCALE) for x, y in hull)
    envelope = grading_OperatingEnvelope(scaled_hull, False)
    # 读数反归一化：roller=2+30*x，speed=20*y，取凸包内点 (0.5,0.5) 与外部点 (5,2)。
    inside = (8.0, 2.0 + 30 * 0.5, 25.0, 20 * 0.5)
    outside = (8.0, 2.0 + 30 * 5.0, 25.0, 20 * 2.0)
    assert envelope.contains_readings(inside)
    assert not envelope.contains_readings(outside)


def test_degraded_envelope_falls_back_to_bounding_box(session):
    # 同工位只给共线点时凸包退化为轴对齐包络，并显式标注降级。
    area = session.replay.fit.booked[0].area
    collinear = tuple(replace(row, readings=(row.readings[0], 10.0, row.readings[2], 5.0 + index))
                      for index, row in enumerate(r for r in session.replay.fit.booked if r.area == area))
    envelope = grading_OperatingEnvelope.from_training(collinear, area)
    assert envelope.degraded
    assert envelope.contains_readings(collinear[0].readings)
    # 两个退化样本点（含包络角点）都必须落在轴对齐包络内。
    two = grading_OperatingEnvelope.from_training(collinear[:2], area)
    assert two.degraded and all(two.contains_readings(row.readings) for row in collinear[:2])
    single = grading_OperatingEnvelope.from_training(collinear[:1], area)
    assert single.degraded and single.contains_readings(collinear[0].readings)
    empty = grading_OperatingEnvelope.from_training((), '不存在的工位')
    assert empty.degraded and not empty.contains_readings((1.0, 2.0, 5.0, 0.0))
