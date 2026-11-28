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

# Tests with a Marconi 2022D connected. The level is at most 0 dBm; the instrument is
# cleared (1 GHz, -127 dBm, no modulation) at the start and at the end.
# Run with, for example:
#   pytest tests/instruments/marconi/test_marconi2022D_with_device.py --device-address "GPIB::2"

import time

import pytest

from pymeasure.instruments.marconi import Marconi2022D


@pytest.fixture(scope="module")
def marconi(connected_device_address):
    instr = Marconi2022D(connected_device_address)
    instr.reset()
    time.sleep(1)
    instr.check_errors()
    yield instr
    instr.reset()


@pytest.fixture
def gen(marconi):
    yield marconi
    assert marconi.check_errors() == []


def test_id_and_clear_state(gen):
    assert gen.id.startswith("2022D")
    assert gen.frequency == 1e9
    assert gen.level == -127
    assert not (gen.am_enabled or gen.fm_enabled or gen.pm_enabled)


@pytest.mark.parametrize("value", [10e3, 99.99999e6, 123.4567e6, 1e9, 10e6])
def test_frequency(gen, value):
    gen.frequency = value
    assert gen.frequency == pytest.approx(value)


def test_level_and_carrier(gen):
    gen.level = 0
    assert gen.level == 0
    gen.rf_enabled = False
    assert gen.rf_enabled is False
    gen.rf_enabled = True
    assert gen.rf_enabled is True


@pytest.mark.parametrize("prop, value", [("am_depth", 30), ("fm_deviation", 5e3),
                                         ("pm_deviation", 1.5)])
def test_modulation(gen, prop, value):
    setattr(gen, prop, value)
    assert getattr(gen, prop) == pytest.approx(value)
    kind = prop[:2]
    setattr(gen, f"{kind}_enabled", True)
    assert getattr(gen, f"{kind}_enabled") is True
    setattr(gen, f"{kind}_enabled", False)


@pytest.mark.parametrize("kind", ["am", "fm", "pm"])
def test_modulation_oscillator(gen, kind):
    setattr(gen, f"{kind}_modulation_frequency", 3000)
    assert getattr(gen, f"{kind}_modulation_frequency") == 3000
    setattr(gen, f"{kind}_source", "external")
    assert getattr(gen, f"{kind}_source") == "external"
    assert getattr(gen, f"{kind}_modulation_frequency") is None
    setattr(gen, f"{kind}_source", "internal")
    setattr(gen, f"{kind}_modulation_frequency", 1000)
    assert getattr(gen, f"{kind}_modulation_frequency") == 1000


def test_error(marconi):
    marconi.write("CF 2000 MZ")         # above 1 GHz
    time.sleep(1)
    assert [e[0] for e in marconi.check_errors()] == [1]
