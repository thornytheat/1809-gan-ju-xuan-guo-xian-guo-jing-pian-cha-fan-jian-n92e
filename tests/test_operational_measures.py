from citralign.size_profile.derivations import grading_derive,grading_scaled_inputs
from citralign.size_repick.service import grading_demand_and_limits

import pytest

grading_READINGS = (8.0, 17.0, 25.0, 10.0)


def test_diameter_pressure_at_working_midpoint():
    grading_actual = grading_derive(grading_READINGS)[4]
    assert grading_actual == pytest.approx(0.25)
    assert grading_scaled_inputs(grading_READINGS)[0] == pytest.approx(0.5)
    assert grading_derive(grading_READINGS)[0] == pytest.approx(0.5)

def test_headroom_at_working_midpoint():
    grading_actual = grading_derive(grading_READINGS)[5]
    assert grading_actual == pytest.approx(0.5)
    assert grading_scaled_inputs(grading_READINGS)[1] == pytest.approx(0.5)
    assert grading_derive(grading_READINGS)[1] == pytest.approx(0.5)

def test_overspeed_at_working_midpoint():
    grading_actual = grading_derive(grading_READINGS)[6]
    assert grading_actual == pytest.approx(0.25)
    assert grading_scaled_inputs(grading_READINGS)[2] == pytest.approx(0.5)
    assert grading_derive(grading_READINGS)[2] == pytest.approx(0.5)

def test_grade_crossing_at_working_midpoint():
    grading_actual = grading_derive(grading_READINGS)[7]
    assert grading_actual == pytest.approx(0.0)
    assert grading_scaled_inputs(grading_READINGS)[3] == pytest.approx(0.5)
    assert grading_derive(grading_READINGS)[3] == pytest.approx(0.5)


def test_size_repick_independent_dimension_capacity():
    grading_required, grading_minutes, threshold, grading_rank, grading_flags = grading_demand_and_limits(grading_READINGS,11.,(4.,16.))
    assert grading_required == pytest.approx(12.25)
    assert grading_minutes == 38
    assert grading_required > 0 and grading_minutes > 0
    assert not grading_flags and grading_rank > 0

def test_size_profile_source_boundaries():
    grading_floor, grading_ceiling = (1.0, 2.0, 5.0, 0.0), (15.0, 32.0, 45.0, 20.0)
    assert grading_scaled_inputs(grading_floor) == (0.,0.,0.,0.)
    assert grading_scaled_inputs(grading_ceiling) == (1.,1.,1.,1.)
    assert len(grading_derive(grading_floor)) == len(grading_derive(grading_ceiling)) == 8
