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

# Tests with a PM 5193 connected. The amplitude stays at 1 Vpp; the setting found at the
# start is restored at the end. The tests share the instrument state and run in order.
# Run with, for example:
#   pytest tests/instruments/philips/test_pm5193_with_device.py --device-address "GPIB::20"

import time

import pytest

from pymeasure.instruments.philips import PM5193
from pymeasure.instruments.philips.pm5193 import Status


@pytest.fixture(scope="module")
def pm5193(connected_device_address):
    instr = PM5193(connected_device_address)
    instr.check_errors()
    found = instr.learn_string
    instr.write("MOF1000WSLD0LA1AC1")
    yield instr
    instr.write(found)


@pytest.fixture
def gen(pm5193):
    yield pm5193
    assert pm5193.check_errors() == []


def test_id(gen):
    assert gen.id.startswith("PM5193/V")


def test_learn_string(gen):
    assert gen.learn_string == "MOF1E3WSLD0LA1AC1"


@pytest.mark.parametrize("value", [1e-4, 12345.678, 50e6, 1000])
def test_frequency(gen, value):
    gen.frequency = value
    assert gen.frequency == pytest.approx(value)


@pytest.mark.parametrize("shape", ["triangle", "square", "sine"])
def test_shape(gen, shape):
    gen.shape = shape
    assert gen.shape == shape


def test_offset(gen):
    gen.offset = 0.5
    assert gen.offset == 0.5
    gen.offset = 0
    assert gen.offset == 0


def test_output_enabled(gen):
    gen.output_enabled = False
    assert gen.output_enabled is False
    gen.output_enabled = True
    assert gen.output_enabled is True


def test_sweep(gen):
    gen.sweep_stop_frequency = 2000
    gen.sweep_time = 10
    gen.modulation = "linear sweep"
    assert gen.modulation == "linear sweep"
    assert gen.sweep_stop_frequency == 2000
    assert gen.sweep_time == 10
    gen.modulation = "off"
    assert gen.modulation == "off"


def test_out_of_range_error(gen):
    gen.shape = "triangle"
    gen.frequency = 1e6             # triangle goes to 200 kHz
    time.sleep(0.2)
    status = gen.status
    gen.frequency = 1000
    gen.shape = "sine"
    gen.check_errors()
    assert status & (Status.OUT_OF_RANGE | Status.INCOMPATIBLE_PARAMETERS)
