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

from pymeasure.instruments.philips import PM6652
from pymeasure.instruments.philips.pm6652 import parse_reading
from pymeasure.test import expected_protocol

# P0 reply with EOI off, as the counter sent it: 8 lines
SETTINGS = ("F01SM02.E-1SS0\nAC1AS0AA0AT0AL+0.00\nBC0BS0BA0BT0BL+0.00\nTL2TO0CE0CH0TE1\n"
            "SQ0HS0LE0MS0SD2\nG0HE0ME0RM0RH0RL0\nSK+000000001.E+00\nSL+000000000.E+01\n")


@pytest.mark.parametrize("reply, value", [
    ("FA 0001.000000E+3", 1000.0),
    ("\x00FA 0000.999995E+3", 999.995),            # in triggered mode a NUL can come first
    ("PA 0001.000004E-3", 1.000004e-3),
    ("FA 000-1234.56E+3", -1234.56e3),             # negative after math: "-" for a zero
    ("FA 12.34E+3", 12.34e3),                      # leading zeros suppressed
    ("VP 00000000.03E+0", 0.03),
    ("VM +0.02,-0.01", [0.02, -0.01]),
    ("TL +0.00,+0.01", [0.0, 0.01]),
    ("MT 000000000.2E+0", 0.2),
])
def test_parse_reading(reply, value):
    assert parse_reading(reply) == pytest.approx(value)


def test_reading():
    with expected_protocol(PM6652, [(None, "FA 0001.000000E+3")]) as inst:
        assert inst.reading == 1000


@pytest.mark.parametrize("function, code", list(PM6652.FUNCTIONS.items()))
def test_function(function, code):
    with expected_protocol(PM6652, [(code, None)]) as inst:
        inst.function_ = function


def test_function_b_voltage_order():
    # QB1 must follow the function code
    assert PM6652.FUNCTIONS["vpp B"] == "F15QB1"
    assert PM6652.FUNCTIONS["vmax vmin B"] == "F14QB1"


@pytest.mark.parametrize("prop, command, value", [
    ("measuring_time", "SM0.2", 0.2),
    ("measuring_time", "SM0.0001", 1e-4),
    ("measuring_time", "SM99", 99),
    ("single_cycle_enabled", "SS1", True),
    ("triggered_mode_enabled", "TE1", True),
    ("triggered_mode_enabled", "TE0", False),
    ("trigger_level_mode", "TL2", "auto"),
    ("trigger_level_mode", "TL1", "manual"),
    ("common_input_enabled", "CE0", False),
    ("external_control", "G3", "average"),
    ("hold_off_enabled", "HE0", False),
    ("check_enabled", "CH1", True),
    ("math_enabled", "ME1", True),
    ("math_k", "SK0.0001", 1e-4),
    ("math_l", "SL-45", -45),
    ("srq_mode", "SQ2", "outside limits"),
    ("eoi_enabled", "MS1", True),
    ("leading_zeros_suppressed", "LE1", True),
])
def test_settings(prop, command, value):
    with expected_protocol(PM6652, [(command, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("channel", ["A", "B"])
@pytest.mark.parametrize("prop, command, value", [
    ("coupling", "C0", "DC"), ("coupling", "C1", "AC"),
    ("slope", "S1", "negative"), ("attenuation", "A1", 10),
    ("impedance", "T1", 50), ("impedance", "T0", 1e6),
    ("trigger_level", "L-1.25", -1.25),
])
def test_channel_settings(channel, prop, command, value):
    with expected_protocol(PM6652, [(channel + command, None)]) as inst:
        setattr(getattr(inst, f"ch_{channel.lower()}"), prop, value)


@pytest.mark.parametrize("prop, value", [
    ("measuring_time", 50e-6), ("measuring_time", 100), ("function_", "frequency B"),
    ("external_control", "trigger"), ("srq_mode", "always"),
])
def test_settings_invalid(prop, value):
    with expected_protocol(PM6652, []) as inst, pytest.raises(ValueError):
        setattr(inst, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("attenuation", 100), ("impedance", 75), ("trigger_level", 51), ("coupling", "GND"),
])
def test_channel_settings_invalid(prop, value):
    with expected_protocol(PM6652, []) as inst, pytest.raises(ValueError):
        setattr(inst.ch_a, prop, value)


def test_trigger_levels():
    with expected_protocol(PM6652, [("RL1", "TL +0.00,+0.01"), ("RL0", None)]) as inst:
        assert inst.trigger_levels == [0.0, 0.01]


def test_actual_measuring_time():
    with expected_protocol(PM6652, [("RM1", "MT 000000000.2E+0"), ("RM0", None)]) as inst:
        assert inst.actual_measuring_time == 0.2


def test_read_settings():
    with expected_protocol(PM6652, [("MS0P0", SETTINGS), ("MS1", None)]) as inst:
        s = inst.read_settings()
    assert s["F"] == 1 and s["SM"] == 0.2 and s["SS"] == 0
    assert s["AC"] == 1 and s["AL"] == 0.0 and s["BC"] == 0 and s["TL"] == 2 and s["TE"] == 1
    assert s["SD"] == 2 and s["G"] == 0 and s["SK"] == 1.0 and s["SL"] == 0.0
    assert s["MS"] == 1
    assert len(s) == 31             # 3 + 5 + 5 + 5 + 5 + 6 + 1 + 1 codes


def test_read_settings_line_per_read():
    lines = SETTINGS.split("\n")[:8]
    with expected_protocol(PM6652, [("MS0P0", lines[0])] + [(None, line) for line in lines[1:]]
                           + [("MS1", None)]) as inst:
        assert inst.read_settings()["SL"] == 0.0


def test_trigger_and_reset():
    with expected_protocol(PM6652, [("X", None), ("D", None), ("MS1", None)]) as inst:
        inst.trigger()
        inst.reset()
