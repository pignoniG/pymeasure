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

import pytest

from pymeasure.instruments.philips import PM5193
from pymeasure.test import expected_protocol

# Replies as the instrument sends them: CR LF, no EOI, sometimes a stray byte after.
# (It can also be 0x80, which only VISA can deliver: see the latin-1 encoding.)
SETTING = b"MOF1E3WSLD0LA1AC1\r\n\x00"
SWEEP = b"MOF10000E3WSLD1.5LA5AC1FF.001TS135SC4\r\n"


def test_id():
    with expected_protocol(PM5193, [("ID?", b"PM5193/V2.5\r\n\x00")]) as inst:
        assert inst.id == "PM5193/V2.5"


def test_learn_string():
    with expected_protocol(PM5193, [("IS?", SETTING)]) as inst:
        assert inst.learn_string == "MOF1E3WSLD0LA1AC1"


@pytest.mark.parametrize("prop, value", [
    ("shape", "sine"), ("frequency", 1000), ("amplitude", 1), ("offset", 0),
    ("output_enabled", True), ("modulation", "off"),
    ("amplitude_rms", None), ("sweep_time", None),
])
def test_get(prop, value):
    with expected_protocol(PM5193, [("IS?", SETTING)]) as inst:
        assert getattr(inst, prop) == value


@pytest.mark.parametrize("prop, value", [
    ("frequency", 10e6), ("offset", 1.5), ("amplitude", 5), ("sweep_stop_frequency", 0.001),
    ("sweep_time", 135), ("modulation", "log sweep"),
])
def test_get_sweep(prop, value):
    with expected_protocol(PM5193, [("IS?", SWEEP)]) as inst:
        assert getattr(inst, prop) == value


def test_get_output_off():
    with expected_protocol(PM5193, [("IS?", "MOF1E3WQLD0LA1AC0\r\n")]) as inst:
        assert inst.output_enabled is False
        # a second query for the shape
    with expected_protocol(PM5193, [("IS?", "MOF1E3WQLD0LA1AC0\r\n")]) as inst:
        assert inst.shape == "square"


@pytest.mark.parametrize("shape, code", list(PM5193.SHAPES.items()))
def test_shape(shape, code):
    with expected_protocol(PM5193, [(code, None)]) as inst:
        inst.shape = shape


@pytest.mark.parametrize("mode, code", list(PM5193.MODULATIONS.items()))
def test_modulation(mode, code):
    with expected_protocol(PM5193, [(code, None)]) as inst:
        inst.modulation = mode


@pytest.mark.parametrize("prop, command, value", [
    ("frequency", "F1000", 1000),
    ("frequency", "F0.0001", 1e-4),
    ("frequency", "F50000000", 50e6),
    ("frequency", "F1234.5678", 1234.5678),
    ("amplitude", "LA1", 1),
    ("amplitude", "LA0.001", 0.0012),           # 1 mV resolution
    ("amplitude", "LA20", 20),
    ("amplitude_rms", "LR0.707", 0.7071),
    ("amplitude_dbm", "LL-45", -45),
    ("offset", "LD-1.5", -1.5),
    ("output_enabled", "AC0", False),
    ("output_enabled", "AC1", True),
    ("modulation_frequency", "FM10000", 10e3),  # no exponent: only its first digit counts
    ("am_depth", "LM50", 50),
    ("fm_deviation", "FD200000", 200e3),
    ("sweep_stop_frequency", "FF0.001", 0.001),
    ("sweep_time", "TS135", 135),
    ("burst_on_cycles", "NB3", 3),
    ("burst_off_cycles", "NO2", 2),
])
def test_set(prop, command, value):
    with expected_protocol(PM5193, [(command, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("frequency", 50e-6), ("frequency", 51e6), ("amplitude", 21), ("amplitude", -1),
    ("amplitude_rms", 8), ("amplitude_dbm", 25), ("offset", 11), ("modulation_frequency", 5),
    ("am_depth", 101), ("fm_deviation", 5e3), ("sweep_time", 1000), ("burst_on_cycles", 0),
    ("shape", "sawtooth"), ("modulation", "pm internal"),
])
def test_set_invalid(prop, value):
    with expected_protocol(PM5193, []) as inst, pytest.raises(ValueError):
        setattr(inst, prop, value)


def test_store_recall():
    with expected_protocol(PM5193, [("RL3", None), ("RR0", None)]) as inst:
        inst.store(3)
        inst.recall(0)
    with expected_protocol(PM5193, []) as inst, pytest.raises(ValueError):
        inst.store(0)
