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

# Tests with an HP 3245A connected. The output terminals are disconnected (TERM OFF)
# after the first test, so whatever is wired to them is not driven, and the module
# ends with a reset (0 V DC on the front terminals). The tests share one instrument
# state and run in order; they keep output relay switching to a minimum.
# Run with, for example:
#   pytest tests/instruments/hp/test_hp3245a_with_device.py --device-address "GPIB0::9::INSTR"

import pytest

from pymeasure.instruments.hp import HP3245A
from pymeasure.instruments.hp.hp3245a import Status


@pytest.fixture(scope="module")
def hp3245a(connected_device_address):
    instr = HP3245A(connected_device_address)
    instr.reset()
    yield instr
    instr.reset()


@pytest.fixture
def ch_a(hp3245a):
    """Channel A with its terminals disconnected; each test must leave no errors."""
    if hp3245a.ch_a.terminal != "OFF":
        hp3245a.ch_a.terminal = "OFF"
    yield hp3245a.ch_a
    assert hp3245a.check_errors() == []


def test_identity_and_reset_state(hp3245a):
    assert hp3245a.id == "HP3245"
    assert hp3245a.firmware_revision > 2000
    assert hp3245a.ready is True
    ch = hp3245a.ch_a
    assert ch.installed is True
    assert ch.function_ == "dc voltage"
    assert ch.output_value == 0
    assert ch.terminal == "FRONT"
    assert ch.autorange_enabled is True
    assert ch.high_resolution_enabled is True
    assert ch.impedance == 0
    assert ch.frequency == 1000
    assert ch.duty_cycle == 50
    assert ch.dc_offset == 0
    assert ch.delay == pytest.approx(0.04)
    assert hp3245a.check_errors() == []


def test_terminal_off(ch_a):
    assert ch_a.terminal == "OFF"


@pytest.mark.parametrize("prop, function, value", [
    ("dc_voltage", "dc voltage", 1.234567),
    ("dc_current", "dc current", -0.0123),
    ("sine_voltage", "sine voltage", 2.828),
    ("square_current", "square current", 0.001),
])
def test_outputs(ch_a, prop, function, value):
    setattr(ch_a, prop, value)
    assert ch_a.function_ == function
    assert ch_a.output_value == pytest.approx(value)


def test_fixed_range_and_error(hp3245a, ch_a):
    ch_a.dc_voltage = 0.5
    assert ch_a.autorange_enabled is True
    assert ch_a.output_range == 1
    ch_a.output_range = 1               # fixes the range: no relay change
    assert ch_a.autorange_enabled is False
    ch_a.dc_voltage = 2                 # above the 1 V range: refused
    assert Status.ERROR in hp3245a.status
    assert [e[0] for e in hp3245a.check_errors()] == [61]
    assert Status.ERROR not in hp3245a.status
    assert ch_a.output_value == 0.5


def test_resolution_and_query_while_settling(ch_a):
    ch_a.high_resolution_enabled = False
    assert ch_a.high_resolution_enabled is False
    assert ch_a.output_value == 0.5
    # back to high resolution takes ~1 s to settle; the query must still be answered
    ch_a.high_resolution_enabled = True
    assert ch_a.high_resolution_enabled is True


def test_waveform_settings(ch_a):
    ch_a.square_voltage = 2
    settings = {"frequency": 12345.678, "duty_cycle": 25, "dc_offset": -0.25,
                "delay": 0.5, "impedance": 50}
    for prop, value in settings.items():
        setattr(ch_a, prop, value)
    for prop, value in settings.items():
        assert getattr(ch_a, prop) == pytest.approx(value), prop


def test_channel_b(hp3245a):
    if hp3245a.ch_b.installed:
        pytest.skip("channel B is installed")
    hp3245a.ch_b.dc_voltage = 1
    assert [e[0] for e in hp3245a.check_errors()] == [62]   # CHANNEL MISSING
