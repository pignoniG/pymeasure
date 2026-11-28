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

# Tests with an Agilent 54624A connected. They don't reset the scope or change channel
# scale, offset or coupling (input relays); settings they change are restored. With a
# signal on channel 1 the measurement tests check it, otherwise they are skipped.
# Run with, for example:
#   pytest tests/instruments/agilent/test_agilent54624A_with_device.py --device-address "GPIB::8"

import numpy as np
import pytest

from pymeasure.instruments.agilent import Agilent54624A


@pytest.fixture(scope="module")
def scope(connected_device_address):
    instr = Agilent54624A(connected_device_address)
    instr.check_errors()
    yield instr
    instr.run()


@pytest.fixture
def restore(scope):
    """Restore the scope settings a test changes, and check for errors."""
    saved = {}
    yield saved
    for prop, value in saved.items():
        setattr(scope, prop, value)
    assert scope.check_errors() == []


def test_identity(scope):
    assert scope.id.startswith("AGILENT TECHNOLOGIES,54624A,")
    assert scope.complete == "1"


def test_channel_settings(scope):
    for channel in (scope.ch_1, scope.ch_2, scope.ch_3, scope.ch_4):
        assert channel.range == pytest.approx(8 * channel.scale)
        assert channel.coupling in ("AC", "DC", "GND")
        assert isinstance(channel.display_enabled, bool)
    assert scope.check_errors() == []


def test_display_and_label(scope, restore):
    ch = scope.ch_4
    display, label = ch.display_enabled, ch.label
    ch.display_enabled = not display
    assert ch.display_enabled is (not display)
    ch.display_enabled = display
    ch.label = "TEST"
    assert ch.label == "TEST"
    ch.label = label


@pytest.mark.parametrize("prop, value", [
    ("timebase_scale", 1e-3), ("timebase_reference", "LEFT"), ("trigger_slope", "NEG"),
    ("trigger_sweep", "NORM"), ("trigger_holdoff", 1e-6), ("acquisition_type", "AVER"),
    ("acquisition_count", 16),
])
def test_settings(scope, restore, prop, value):
    restore[prop] = getattr(scope, prop)
    setattr(scope, prop, value)
    assert getattr(scope, prop) == (pytest.approx(value) if isinstance(value, float) else value)


def test_download_waveform(scope, restore):
    restore["timebase_mode"] = scope.timebase_mode
    scope.timebase_mode = "MAIN"
    time, volts = scope.download_waveform("channel1", points=1000)
    assert len(time) == len(volts) == 1000
    assert np.all(np.diff(time) > 0)
    rng, offset = scope.ch_1.range, scope.ch_1.offset
    assert np.all(np.abs(volts - offset) <= rng / 2 * 1.05)


def test_measurements(scope):
    vpp = scope.ch_1.voltage_pp
    frequency = scope.ch_1.frequency
    if frequency > 1e37:
        pytest.skip("no periodic signal on channel 1")
    assert vpp > 0
    assert scope.ch_1.period == pytest.approx(1 / frequency, rel=1e-2)
