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


# Tests with an HP 3456A connected. Nothing needs to be connected to the inputs.
# Run with, for example:
#   pytest tests/instruments/hp/test_hp3456a_with_device.py --device-address "GPIB0::22::INSTR"

import time

import pytest

from pymeasure.instruments.hp import HP3456A
from pymeasure.instruments.hp.hp3456a import Status


@pytest.fixture(scope="module")
def hp3456a(connected_device_address):
    instr = HP3456A(connected_device_address)
    yield instr
    instr.reset()


@pytest.fixture
def dcv_hold(hp3456a):
    hp3456a.reset()
    time.sleep(1)
    hp3456a.function_ = "DCV"
    hp3456a.trigger_mode = "hold"
    hp3456a.nplc = 1
    return hp3456a


def test_reset_registers(hp3456a):
    hp3456a.reset()
    time.sleep(1)
    assert hp3456a.sample_count == 1
    assert hp3456a.nplc == 10
    assert hp3456a.trigger_delay == 0
    assert hp3456a.y_register == 1
    assert hp3456a.z_register == 0
    assert hp3456a.display_digits in (5, 6)     # stock ROM: 5, 7½-digit ROM: 6


def test_reading(dcv_hold):
    dcv_hold.voltage_range = 10
    assert isinstance(dcv_hold.reading, float)


def test_multiple_readings(dcv_hold):
    dcv_hold.sample_count = 3
    readings = dcv_hold.reading
    assert len(readings) == 3
    dcv_hold.sample_count = 1


@pytest.mark.parametrize("nplc", [0.1, 1, 10])
def test_nplc(dcv_hold, nplc):
    dcv_hold.nplc = nplc
    assert dcv_hold.nplc == nplc


def test_sample_count(dcv_hold):
    dcv_hold.sample_count = 7
    assert dcv_hold.sample_count == 7
    dcv_hold.sample_count = 1


def test_trigger_delay(dcv_hold):
    dcv_hold.trigger_delay = 0.25
    assert dcv_hold.trigger_delay == pytest.approx(0.25)


def test_registers(dcv_hold):
    dcv_hold.y_register = 2.5
    dcv_hold.z_register = -1
    assert dcv_hold.y_register == pytest.approx(2.5)
    assert dcv_hold.z_register == pytest.approx(-1)


def test_statistics(dcv_hold):
    dcv_hold.math_function = "STATISTICS"
    dcv_hold.sample_count = 4
    readings = dcv_hold.reading
    assert len(readings) == 4
    assert dcv_hold.statistics_count == 4
    assert isinstance(dcv_hold.statistics_mean, float)
    dcv_hold.math_function = "OFF"
    dcv_hold.sample_count = 1


def test_terminals_used(dcv_hold):
    assert dcv_hold.terminals_used in ("FRONT", "REAR")


def test_data_ready(dcv_hold):
    dcv_hold.srq_mask = Status.DATA_READY
    dcv_hold.trigger()
    time.sleep(0.5)
    assert dcv_hold.status & Status.DATA_READY
    dcv_hold.read()
    dcv_hold.srq_mask = 0


def test_check_errors(dcv_hold):
    dcv_hold.srq_mask = Status.ERROR
    assert dcv_hold.check_errors() == []
    dcv_hold.resistance_range = 1e7     # 10 MOhm range in DCV: illegal instrument state
    time.sleep(0.2)
    assert dcv_hold.check_errors() != []
    dcv_hold.srq_mask = 0
