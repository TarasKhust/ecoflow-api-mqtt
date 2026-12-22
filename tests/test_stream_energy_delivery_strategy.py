"""Tests for the Stream energy delivery strategy select.

The EcoFlow app's "Energy delivery strategy" is reported as
``powConsumptionMeasurement``: 1 = semi-automated monitoring (base load),
2 = smart meter monitoring. Drives the actual EcoFlowStreamSelect class with a
fake coordinator (no I/O).
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any

from custom_components.ecoflow_api.const import (
    DEVICE_TYPE_STREAM_AC_PRO,
    DEVICE_TYPE_STREAM_ULTRA_X,
)
from custom_components.ecoflow_api.select import (
    DEVICE_SELECT_MAP,
    EcoFlowStreamSelect,
)

SELECT_KEY = "energy_delivery_strategy"
SEMI_AUTOMATED = "Semi-automated Monitoring"
SMART_METER = "Smart Meter Monitoring"

STREAM_DEVICE_TYPES = (
    DEVICE_TYPE_STREAM_ULTRA_X,
    "stream_ultra_x",
    "stream_ultra",
    "Stream Ultra",
    DEVICE_TYPE_STREAM_AC_PRO,
    "Stream AC Pro",
)


def make_entity(
    data: dict[str, Any] | None,
    device_type: str = DEVICE_TYPE_STREAM_ULTRA_X,
) -> tuple[EcoFlowStreamSelect, SimpleNamespace]:
    """Build the real entity with a fake coordinator (no I/O)."""
    coordinator = SimpleNamespace(
        device_sn="SN",
        device_type=device_type,
        data=data,
        calls=[],
        refreshes=0,
    )

    async def fake_send(command: dict[str, Any]) -> bool:
        coordinator.calls.append(command)
        return True

    async def fake_refresh() -> None:
        coordinator.refreshes += 1

    coordinator.async_send_command = fake_send
    coordinator.async_request_refresh = fake_refresh
    entry = SimpleNamespace(entry_id="test_entry")
    select_def = DEVICE_SELECT_MAP[device_type][SELECT_KEY]
    return EcoFlowStreamSelect(coordinator, entry, SELECT_KEY, select_def), coordinator


class StreamEnergyDeliveryStrategyStateTest(unittest.TestCase):
    def test_stream_models_offer_both_strategies_only(self) -> None:
        for device_type in STREAM_DEVICE_TYPES:
            with self.subTest(device_type=device_type):
                entity, _ = make_entity({}, device_type)
                self.assertEqual(entity.options, [SEMI_AUTOMATED, SMART_METER])

    def test_reported_value_maps_to_option(self) -> None:
        for value, option in ((1, SEMI_AUTOMATED), (2, SMART_METER)):
            with self.subTest(value=value):
                entity, _ = make_entity({"powConsumptionMeasurement": value})
                self.assertEqual(entity.current_option, option)

    def test_missing_or_unknown_value_stays_unknown(self) -> None:
        for data in (
            None,
            {},
            {"powConsumptionMeasurement": None},
            {"powConsumptionMeasurement": 0},
            {"powConsumptionMeasurement": 3},
        ):
            with self.subTest(data=data):
                entity, _ = make_entity(data)
                self.assertIsNone(entity.current_option)

    def test_non_integer_value_stays_unknown(self) -> None:
        for value in (True, False, "1", 1.0, [1], {"value": 1}):
            with self.subTest(value=value):
                entity, _ = make_entity({"powConsumptionMeasurement": value})
                self.assertIsNone(entity.current_option)

    def test_independent_of_operating_mode(self) -> None:
        entity, _ = make_entity(
            {
                "energyStrategyOperateMode.operateSelfPoweredOpen": True,
                "powConsumptionMeasurement": 1,
            }
        )
        self.assertEqual(entity.current_option, SEMI_AUTOMATED)


class StreamEnergyDeliveryStrategyCommandTest(unittest.IsolatedAsyncioTestCase):
    async def test_selecting_option_sends_strategy_value(self) -> None:
        for option, value in ((SEMI_AUTOMATED, 1), (SMART_METER, 2)):
            with self.subTest(option=option):
                entity, coordinator = make_entity({"powConsumptionMeasurement": 2})
                await entity.async_select_option(option)
                self.assertEqual(
                    coordinator.calls,
                    [
                        {
                            "sn": "SN",
                            "cmdId": 17,
                            "cmdFunc": 254,
                            "dirDest": 1,
                            "dirSrc": 1,
                            "dest": 2,
                            "needAck": True,
                            "params": {"cfgPowConsumptionMeasurement": value},
                        }
                    ],
                )
                self.assertEqual(coordinator.refreshes, 1)

    async def test_invalid_option_sends_nothing(self) -> None:
        entity, coordinator = make_entity({"powConsumptionMeasurement": 2})
        await entity.async_select_option("Turbo")
        self.assertEqual(coordinator.calls, [])


if __name__ == "__main__":
    unittest.main()
