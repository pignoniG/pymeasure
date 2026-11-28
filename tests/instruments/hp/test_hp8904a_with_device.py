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

# Tests with an HP 8904A connected. Channel A goes to output 1 with at most 1 V; the
# instrument is preset at the start and at the end. The tests run in order.
# Run with, for example:
#   pytest tests/instruments/hp/test_hp8904a_with_device.py --device-address "GPIB::26"

import pytest

from pymeasure.instruments.hp import HP8904A


@pytest.fixture(scope="module")
def hp8904a(connected_device_address):
    instr = HP8904A(connected_device_address)
    instr.check_errors()
    instr.reset()
    yield instr
    instr.reset()


@pytest.fixture
def synth(hp8904a):
    yield hp8904a
    assert hp8904a.check_errors() == []


def test_id(synth):
    assert synth.id.startswith("HP 8904A")


def test_channel_a(synth):
    ch = synth.ch_a
    ch.destination = "output 1"         # first: changing it zeroes the amplitude
    ch.shape = "sine"
    ch.frequency = 1234.5
    ch.amplitude = 0.5
    ch.phase = 90
    synth.output_1_enabled = True
    assert ch.destination == "output 1"
    assert ch.shape == "sine"
    assert ch.frequency == 1234.5
    assert ch.amplitude == 0.5
    assert ch.phase == 90


@pytest.mark.parametrize("shape", ["square", "triangle", "ramp", "sine"])
def test_shapes(synth, shape):
    synth.ch_a.shape = shape
    assert synth.ch_a.shape == shape


def test_mode_resets_channels(synth):
    synth.mode = "channel configuration"
    assert synth.ch_a.frequency == 1000


def test_error(synth):
    synth.ch_a.shape = "square"
    synth.ch_a.frequency = 100e3        # square goes to 50 kHz
    errors = synth.check_errors()
    synth.ch_a.shape = "sine"
    assert errors and errors[0][0] in (109, 123, 150)
