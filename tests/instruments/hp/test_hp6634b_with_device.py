#
# This file is part of the PyMeasure package.
#
# Copyright (c) 2013-2026 PyMeasure Developers
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#

# Tests with an HP 6634B connected. The output goes to at most 5 V with a 50 mA limit
# and is off and at 0 V at the end; nothing needs to be connected.
# Run with, for example:
#   pytest tests/instruments/hp/test_hp6634b_with_device.py --device-address "GPIB::6"

import time

import pytest

from pymeasure.instruments.hp import HP6634B
from pymeasure.instruments.hp.hp6634b import OperationStatus, QuestionableStatus


@pytest.fixture(scope="module")
def hp6634b(connected_device_address):
    instr = HP6634B(connected_device_address)
    instr.clear()
    instr.output_enabled = False
    instr.voltage_setpoint = 0
    instr.current_limit = 0.05
    yield instr
    instr.output_enabled = False
    instr.voltage_setpoint = 0


@pytest.fixture
def psu(hp6634b):
    yield hp6634b
    assert hp6634b.check_errors() == []


def test_identity(psu):
    assert psu.id.startswith("HEWLETT-PACKARD,6634B")
    assert psu.complete == "1"


@pytest.mark.parametrize("value", [2.0, 5.0])
def test_output_voltage(psu, value):
    psu.voltage_setpoint = value
    psu.output_enabled = True
    time.sleep(1)
    assert psu.voltage_setpoint == value
    assert psu.voltage == pytest.approx(value, abs=0.06)     # 0.05 % + 51 mV
    assert OperationStatus.CONSTANT_VOLTAGE in psu.operation_status
    assert psu.questionable_status == QuestionableStatus(0)


def test_output_off(psu):
    psu.output_enabled = False
    time.sleep(0.5)
    assert psu.output_enabled is False
    assert abs(psu.voltage) < 0.1


@pytest.mark.parametrize("prop, value", [
    ("current_limit", 0.02), ("ovp_level", 50), ("current_protection_enabled", True),
    ("protection_delay", 0.2), ("current_range", 0.02),
])
def test_settings(psu, prop, value):
    old = getattr(psu, prop)
    setattr(psu, prop, value)
    new = getattr(psu, prop)
    setattr(psu, prop, old)
    assert new == pytest.approx(value)
