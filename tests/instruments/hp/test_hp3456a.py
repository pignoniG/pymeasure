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

from pymeasure.instruments.hp import HP3456A
from pymeasure.instruments.hp.hp3456a import Status
from pymeasure.test import expected_protocol


@pytest.mark.parametrize("function, code", [
    ("DCV", "S0F1"), ("ACV", "S0F2"), ("ACDCV", "S0F3"), ("R2W", "S0F4"), ("R4W", "S0F5"),
    ("DCV_RATIO", "S1F1"), ("ACV_RATIO", "S1F2"), ("ACDCV_RATIO", "S1F3"),
    ("R2W_OC", "S1F4"), ("R4W_OC", "S1F5"),
])
def test_function(function, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.function_ = function


def test_function_invalid():
    with expected_protocol(HP3456A, []) as inst, pytest.raises(ValueError):
        inst.function_ = "DCI"


@pytest.mark.parametrize("value, code", [(0.1, "R2"), (1, "R3"), (10, "R4"), (100, "R5"),
                                         (1000, "R6")])
def test_voltage_range(value, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.voltage_range = value


@pytest.mark.parametrize("value, code", [(100, "R2"), (1e3, "R3"), (1e4, "R4"), (1e5, "R5"),
                                         (1e6, "R6"), (1e7, "R7"), (1e8, "R8"), (1e9, "R9")])
def test_resistance_range(value, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.resistance_range = value


def test_voltage_range_invalid():
    with expected_protocol(HP3456A, []) as inst, pytest.raises(ValueError):
        inst.voltage_range = 1e4


def test_autorange():
    with expected_protocol(HP3456A, [("R1", None)]) as inst:
        inst.autorange()


@pytest.mark.parametrize("mode, code", [("internal", "T1"), ("external", "T2"), ("hold", "T4")])
def test_trigger_mode(mode, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.trigger_mode = mode


def test_trigger():
    with expected_protocol(HP3456A, [("T3", None)]) as inst:
        inst.trigger()


def test_reading():
    with expected_protocol(HP3456A, [("T3", "+10.00090E+0")]) as inst:
        assert inst.reading == pytest.approx(10.0009)


def test_reading_multiple():
    with expected_protocol(
        HP3456A, [("T3", "+1.234567E+0,-12.34567E-3,+0.000123E+0")]
    ) as inst:
        assert inst.reading == pytest.approx([1.234567, -0.01234567, 0.000123])


def test_reading_overload():
    with expected_protocol(HP3456A, [("T3", "+1999999.E+9")]) as inst:
        assert inst.reading == pytest.approx(1.999999e15)


@pytest.mark.parametrize("reply, value", [
    ("+1.034568E+0", 1.034568), ("+108.8300E+0", 108.83), ("-012.3457E-3", -0.0123457),
    ("+01.30000E+3", 1300.0),           # ohms are reported in Ohm
    ("+1.0345678E+0", 1.0345678),       # 7½-digit mode
])
def test_reading_formats(reply, value):
    with expected_protocol(HP3456A, [("T3", reply)]) as inst:
        assert inst.reading == pytest.approx(value)


@pytest.mark.parametrize("prop, code", [
    ("autozero_enabled", "Z"), ("filter_enabled", "FL"), ("display_enabled", "D"),
    ("reading_storage_enabled", "RS"), ("system_output_enabled", "SO"),
])
@pytest.mark.parametrize("value, digit", [(True, "1"), (False, "0")])
def test_boolean_settings(prop, code, value, digit):
    with expected_protocol(HP3456A, [(code + digit, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("function, code", [
    ("OFF", "M0"), ("PASS_FAIL", "M1"), ("STATISTICS", "M2"), ("NULL", "M3"), ("DBM", "M4"),
    ("THERMISTOR_F", "M5"), ("THERMISTOR_C", "M6"), ("SCALE", "M7"), ("PERCENT_ERROR", "M8"),
    ("DB", "M9"), ("RTD_F", "M5"), ("RTD_C", "M6"),
])
def test_math_function(function, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.math_function = function


@pytest.mark.parametrize("value, code", [(0.01, "0.01STI"), (0.1, "0.1STI"), (1, "1STI"),
                                         (10, "10STI"), (100, "100STI")])
def test_nplc_setter(value, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.nplc = value


def test_nplc_getter():
    with expected_protocol(HP3456A, [("REI", "+10.00000E+0")]) as inst:
        assert inst.nplc == 10


def test_nplc_invalid():
    with expected_protocol(HP3456A, []) as inst, pytest.raises(ValueError):
        inst.nplc = 2


def test_sample_count():
    with expected_protocol(HP3456A, [("10STN", None), ("REN", "+10.00000E+0")]) as inst:
        inst.sample_count = 10
        assert inst.sample_count == 10


def test_display_digits():
    with expected_protocol(HP3456A, [("6STG", None), ("REG", "+6.000000E+0"),
                                     ("7STG", None)]) as inst:
        inst.display_digits = 6
        assert inst.display_digits == 6
        inst.display_digits = 7


def test_trigger_delay():
    with expected_protocol(HP3456A, [("0.5STD", None), ("-1STD", None),
                                     ("RED", "+0.650000E+0")]) as inst:
        inst.trigger_delay = 0.5
        inst.trigger_delay = -1
        assert inst.trigger_delay == pytest.approx(0.65)


@pytest.mark.parametrize("prop, letter", [
    ("lower_register", "L"), ("upper_register", "U"), ("y_register", "Y"), ("z_register", "Z"),
    ("r_register", "R"),
])
def test_registers(prop, letter):
    with expected_protocol(HP3456A, [(f"2.5ST{letter}", None),
                                     (f"RE{letter}", "+2.500000E+0")]) as inst:
        setattr(inst, prop, 2.5)
        assert getattr(inst, prop) == 2.5


def test_statistics():
    with expected_protocol(HP3456A, [("REM", "+1.000005E+0"), ("REV", "+2.500000E-9"),
                                     ("REC", "+12.00000E+0")]) as inst:
        assert inst.statistics_mean == pytest.approx(1.000005)
        assert inst.statistics_variance == pytest.approx(2.5e-9)
        assert inst.statistics_count == 12


@pytest.mark.parametrize("mask, code", [(0, "SM000"), (Status.DATA_READY, "SM004"),
                                        (Status.ERROR | Status.DATA_READY, "SM024"),
                                        (255, "SM377")])
def test_srq_mask(mask, code):
    with expected_protocol(HP3456A, [(code, None)]) as inst:
        inst.srq_mask = mask


@pytest.mark.parametrize("reply, value", [("1", "FRONT"), ("0", "REAR")])
def test_terminals_used(reply, value):
    with expected_protocol(HP3456A, [("SW1", reply)]) as inst:
        assert inst.terminals_used == value


def test_reset():
    with expected_protocol(HP3456A, [("H", None)]) as inst:
        inst.reset()
