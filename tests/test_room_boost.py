"""A room thermostat in boost mode must make SAT heat that room, even though it keeps its set-back target."""

from types import SimpleNamespace

import pytest
from homeassistant.components.climate import HVACMode
from homeassistant.core import State

from custom_components.sat.area import Area, Areas, effective_target_temperature
from custom_components.sat.const import CONF_HEATING_SYSTEM, CONF_ROOM_BOOST_TEMPERATURE, OPTIONS_DEFAULTS
from custom_components.sat.types import HeatingSystem
from tests.const import make_config

ROOM = "climate.bedroom"


def _room(preset_mode=None, temperature=7.5, current_temperature=14.2) -> State:
    attributes = {"temperature": temperature, "current_temperature": current_temperature}
    if preset_mode is not None:
        attributes["preset_mode"] = preset_mode

    return State(ROOM, "auto", attributes)


def test_boost_raises_a_set_back_target():
    assert effective_target_temperature(_room("boost"), 21.0) == 21.0


def test_boost_keeps_a_target_already_above_the_boost_temperature():
    assert effective_target_temperature(_room("boost", temperature=22.5), 21.0) == 22.5


def test_boost_without_a_reported_target_uses_the_boost_temperature():
    assert effective_target_temperature(_room("boost", temperature=None), 21.0) == 21.0


def test_other_presets_and_rooms_without_presets_keep_their_target():
    assert effective_target_temperature(_room("week_program_1"), 21.0) == 7.5
    assert effective_target_temperature(_room(), 21.0) == 7.5


def test_a_boost_temperature_of_zero_disables_it():
    assert effective_target_temperature(_room("boost"), 0.0) == 7.5


def test_default_boost_temperature_is_21():
    assert make_config().room_boost_temperature == 21.0


async def test_boosting_area_demands_heat(hass):
    hass.states.async_set(ROOM, "auto", dict(_room("boost").attributes))

    config = make_config(data={CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS}, options=dict(OPTIONS_DEFAULTS))
    area = Area(config, ROOM)
    await area.async_added_to_hass(hass, "device.test")

    assert area.target_temperature == 21.0
    assert area.temperature_state.error == round(21.0 - 14.2, 2)
    assert area.is_calling is True


async def test_area_ignores_boost_when_disabled(hass):
    hass.states.async_set(ROOM, "auto", dict(_room("boost").attributes))

    config = make_config(data={CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS}, options={CONF_ROOM_BOOST_TEMPERATURE: 0})
    area = Area(config, ROOM)
    await area.async_added_to_hass(hass, "device.test")

    assert area.target_temperature == 7.5
    assert area.is_calling is False


@pytest.mark.parametrize(
    ("domains", "data", "options", "config"),
    [([], {CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS}, {}, {})],
)
async def test_boost_starting_and_ending_resets_the_room_pid(hass, demand_control, monkeypatch):
    hass.states.async_set("sensor.test_outside_sensor", "5")

    resets: list[str] = []
    monkeypatch.setattr(Areas._PIDs, "reset", lambda _self, entity_id=None: resets.append(entity_id))

    async def change(old: State, new: State) -> None:
        await demand_control._async_climate_changed(SimpleNamespace(data={"old_state": old, "new_state": new}))

    await change(_room("week_program_1"), _room("boost"))
    assert resets == [ROOM]

    await change(_room("boost"), _room("boost"))
    assert resets == [ROOM]

    await change(_room("boost"), _room("week_program_1"))
    assert resets == [ROOM, ROOM]


async def test_room_in_heat_mode_without_presets_is_unaffected(hass):
    hass.states.async_set(ROOM, HVACMode.HEAT, {"temperature": 20.0, "current_temperature": 18.0})

    config = make_config(data={CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS}, options=dict(OPTIONS_DEFAULTS))
    area = Area(config, ROOM)
    await area.async_added_to_hass(hass, "device.test")

    assert area.target_temperature == 20.0
