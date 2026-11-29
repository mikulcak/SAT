"""The modulation sync sensor compares what the boiler reports with what it was actually given."""

from types import SimpleNamespace

from custom_components.sat.binary_sensor import SatRelativeModulationSyncSensor, SatSyncSensor


def _sensor(requested: int, reported: float, minimum_power: int = 21) -> SatRelativeModulationSyncSensor:
    sensor = SatRelativeModulationSyncSensor.__new__(SatRelativeModulationSyncSensor)
    SatSyncSensor.__init__(sensor, delay=0)
    sensor._heating_control = SimpleNamespace(relative_modulation_value=requested)
    sensor._coordinator = SimpleNamespace(
        hot_water_active=False,
        maximum_relative_modulation_value=reported,
        applied_relative_modulation=lambda value: max(value, minimum_power),
    )
    return sensor


def test_pwm_minimum_raised_to_boiler_minimum_is_in_sync():
    assert _sensor(requested=0, reported=21).is_on is False


def test_full_modulation_is_in_sync():
    assert _sensor(requested=100, reported=100).is_on is False


def test_real_mismatch_is_a_problem():
    assert _sensor(requested=0, reported=100).is_on is True
