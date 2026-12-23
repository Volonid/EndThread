import pytest

from run import compare, judge


def test_half_the_time_is_twice_as_fast():
    assert compare([10, 20, 30], [5, 10, 15]) == pytest.approx((2, 0))


def test_a_world_that_gets_slower_does_not_matter():
    assert compare([10, 20, 40, 80], [9, 18, 36, 72]) == pytest.approx((1 / 0.9, 0))


def test_noise_alone_is_not_a_speedup():
    assert compare([20, 10], [10, 20])[0] == pytest.approx(1)


def test_uneven_measurements_are_refused():
    with pytest.raises(ValueError):
        compare([1, 2], [1])


@pytest.mark.parametrize(
    "speedup, margin, check, check_margin, expected",
    [
        (1.10, 0.03, 1.00, 0.01, "PASS: faster"),
        (1.03, 0.04, 1.00, 0.01, "PASS: no measurable difference"),
        (1.03, 0.01, 1.04, 0.02, "PASS: no measurable difference"),
        (0.95, 0.01, 1.00, 0.01, "PASS: slightly slower"),
        (0.80, 0.02, 1.00, 0.01, "FAIL: too slow"),
        (0.80, 0.30, 1.00, 0.01, "PASS: no measurable difference"),
    ],
)
def test_judge(speedup, margin, check, check_margin, expected):
    assert judge(speedup, margin, check, check_margin, max_slowdown=0.10) == expected
