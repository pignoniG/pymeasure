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

# Tests with a PM 6652 connected. They need a periodic signal on input A, for example
# 1 kHz, 1 Vpp from a function generator. The input relays stay at their defaults.
# Run with, for example:
#   pytest tests/instruments/philips/test_pm6652_with_device.py --device-address "GPIB::10"

import pytest

from pymeasure.instruments.philips import PM6652


@pytest.fixture(scope="module")
def pm6652(connected_device_address):
    instr = PM6652(connected_device_address)
    instr.check_errors()
    instr.reset()
    yield instr
    instr.reset()


@pytest.fixture
def counter(pm6652):
    yield pm6652
    assert pm6652.check_errors() == []


def test_reset_settings(counter):
    s = counter.read_settings()
    assert (s["F"], s["SM"], s["TL"], s["TE"], s["ME"]) == (1, 0.1, 2, 0, 0)
    assert (s["AC"], s["AA"], s["AT"], s["BC"]) == (1, 0, 0, 0)
    assert s["MS"] == 1


def test_frequency_and_period(counter):
    counter.measuring_time = 0.2
    assert counter.actual_measuring_time == pytest.approx(0.2)
    counter.function_ = "frequency A"
    frequency = counter.reading
    counter.function_ = "period A"
    period = counter.reading
    counter.function_ = "frequency A"
    assert frequency > 0
    assert frequency * period == pytest.approx(1, rel=1e-4)


def test_triggered_mode(counter):
    counter.triggered_mode_enabled = True
    counter.trigger()
    assert counter.reading > 0
    counter.triggered_mode_enabled = False


def test_voltages(counter):
    counter.function_ = "vpp A"
    vpp = counter.reading
    counter.function_ = "vmax vmin A"
    vmax, vmin = counter.reading
    counter.function_ = "frequency A"
    assert vpp > 0
    assert vmax > vmin


def test_trigger_levels(counter):
    levels = counter.trigger_levels
    assert len(levels) == 2


def test_programming_error(pm6652):
    pm6652.write("F99")
    assert pm6652.check_errors() == ["programming error"]
    assert pm6652.check_errors() == []          # reading the status released it
    assert pm6652.reading > 0
