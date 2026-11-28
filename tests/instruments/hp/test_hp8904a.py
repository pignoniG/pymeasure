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

from pymeasure.instruments.hp import HP8904A
from pymeasure.test import expected_protocol

# replies as the instrument sends them


def test_id():
    with expected_protocol(HP8904A, [(
        "ID", "HP 8904A Opts 02/01/03                  Firmware Revision 00790A Serial No 05702",
    )]) as inst:
        assert inst.id == "HP 8904A Opts 02/01/03 Firmware Revision 00790A Serial No 05702"


@pytest.mark.parametrize("reply, errors", [
    ("000", []),
    ("015", [[15, "the selected function cannot be performed in the present mode"]]),
    ("043", [[43, "a number was sent when none was expected"]]),
    ("250", [[250, "unknown error"]]),
])
def test_check_errors(reply, errors):
    with expected_protocol(HP8904A, [("HP", reply)]) as inst:
        assert inst.check_errors() == errors


@pytest.mark.parametrize("channel", ["A", "B", "C", "D"])
@pytest.mark.parametrize("prop, query, reply, value", [
    ("frequency", "FR{}?", "0001234.5", 1234.5),
    ("amplitude", "AP{}?", "00.000140", 0.00014),
    ("amplitude", "AP{}?", "-01.500000", -1.5),
    ("phase", "PH{}?", "0090.0", 90),
    ("shape", "WF{}?", "00001", "sine"),
    ("shape", "WF{}?", "00006", "square"),
    ("destination", "DE{}?", "00012", "output 1"),
    ("destination", "DE{}?", "00013", "output 2"),
    ("destination", "DE{}?", "00016", "off"),
    ("destination", "DE{}?", "00007", "am"),
])
def test_channel_get(channel, prop, query, reply, value):
    with expected_protocol(HP8904A, [(query.format(channel), reply)]) as inst:
        assert getattr(getattr(inst, f"ch_{channel.lower()}"), prop) == value


@pytest.mark.parametrize("prop, command, value", [
    ("frequency", "FRA1000.1HZ", 1000.1),
    ("frequency", "FRA600000.0HZ", 600e3),
    ("amplitude", "APA1.250000VL", 1.25),
    ("amplitude", "APA0.000010VL", 1e-5),          # no exponent
    ("amplitude", "APA-9.000000VL", -9),
    ("phase", "PHA90.0DG", 90),
    ("shape", "WFARA", "ramp"),
    ("shape", "WFADC", "dc"),
    ("shape", "WFANS", "noise"),
    ("destination", "DEAOC1", "output 1"),
    ("destination", "DEAOF", "off"),
    ("destination", "DEAPU", "pulse"),
])
def test_channel_set(prop, command, value):
    with expected_protocol(HP8904A, [(command, None)]) as inst:
        setattr(inst.ch_a, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("frequency", 601e3), ("frequency", -1), ("amplitude", 11), ("phase", 360),
    ("shape", "sawtooth"), ("destination", "output 3"),
])
def test_channel_set_invalid(prop, value):
    with expected_protocol(HP8904A, []) as inst, pytest.raises(ValueError):
        setattr(inst.ch_a, prop, value)


@pytest.mark.parametrize("prop, command, value", [
    ("mode", "GM0", "channel configuration"),
    ("mode", "GM3", "dtmf sequence"),
    ("output_1_enabled", "OO1ON", True),
    ("output_2_enabled", "OO2OF", False),
    ("output_1_floating", "FC1OF", False),
    ("output_2_floating", "FC2ON", True),
    ("output_1_filter", "FS1AU", "auto"),
    ("output_2_filter", "FS2LO", "gaussian"),
    ("srq_mask", "SM16", 16),
    ("special_functions", "SF17", 17),
])
def test_set(prop, command, value):
    with expected_protocol(HP8904A, [(command, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("prop, query, reply, value", [
    ("srq_mask", "RM", "019", 19),
    ("special_functions", "RSF", "00000", 0),
    ("external_reference", "EO", "001", True),
    ("next_error", "HP", "000", 0),
])
def test_get(prop, query, reply, value):
    with expected_protocol(HP8904A, [(query, reply)]) as inst:
        assert getattr(inst, prop) == value


def test_methods():
    with expected_protocol(HP8904A, [("PS", None), ("GM0", None), ("EM", None), ("PR", None),
                                     ("RP", None), ("SV3", None), ("RC11", None)]) as inst:
        inst.reset()
        inst.exit_mode()
        inst.reset_phase()
        inst.reset_reverse_power()
        inst.save(3)
        inst.recall(11)
    with expected_protocol(HP8904A, []) as inst, pytest.raises(ValueError):
        inst.save(12)
