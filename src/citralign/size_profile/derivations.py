from .contracts import grading_Signals

grading_FEATURE_NAMES = ('diameter', 'roller_gap', 'feed_rate', 'speed_gap', 'diameter_pressure', 'headroom', 'overspeed', 'grade_crossing')


def grading_derive(values):
    grading_diameter, grading_roller_gap, grading_feed_rate, grading_speed_gap = grading_scaled_inputs(values)
    grading_diameter_pressure = grading_diameter*grading_roller_gap
    grading_headroom = 1-grading_roller_gap
    grading_overspeed = grading_feed_rate*grading_speed_gap
    grading_grade_crossing = abs(grading_diameter-grading_roller_gap)
    return (grading_diameter, grading_roller_gap, grading_feed_rate, grading_speed_gap,
            grading_diameter_pressure, grading_headroom, grading_overspeed, grading_grade_crossing)


def grading_signal_row(ticket):
    grading_derived = grading_derive(ticket.readings)
    return grading_Signals(ticket.reference, ticket.area, grading_derived, ticket.readings, ticket.outcome, ticket.censored)


def grading_scaled_inputs(values):
    grading_diameter, grading_roller_gap, grading_feed_rate, grading_speed_gap = values
    grading_diameter_fraction = (grading_diameter - 1.) / (15. - 1.)
    grading_roller_gap_fraction = (grading_roller_gap - 2.) / (32. - 2.)
    grading_feed_rate_fraction = (grading_feed_rate - 5.) / (45. - 5.)
    grading_speed_gap_fraction = (grading_speed_gap - 0.) / (20. - 0.)
    return grading_diameter_fraction, grading_roller_gap_fraction, grading_feed_rate_fraction, grading_speed_gap_fraction


def grading_feature_facts(values):
    grading_normalized = grading_scaled_inputs(values)
    grading_calculated = grading_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(grading_pos, 4), 'derived': round(grading_mix, 5)}
            for name, raw, grading_pos, grading_mix in zip(grading_FEATURE_NAMES[:4], values, grading_normalized, grading_calculated[4:], strict=True)]
