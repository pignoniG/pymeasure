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

from pymeasure.instruments.hp import HP3245A
from pymeasure.instruments.hp.hp3245a import Status
from pymeasure.test import expected_protocol

# Replies are as the instrument sends them (6-digit integers, 8-digit reals).


def test_id():
    with expected_protocol(HP3245A, [("ID?", "HP3245")]) as inst:
        assert inst.id == "HP3245"


def test_firmware_revision():
    with expected_protocol(HP3245A, [("REV?", "  2843")]) as inst:
        assert inst.firmware_revision == 2843


def test_reset():
    with expected_protocol(HP3245A, [("RESET;END ON;INBUF ON", None)]) as inst:
        inst.reset()


def test_clear():
    with expected_protocol(HP3245A, [("CLR", None)]) as inst:
        inst.clear()


@pytest.mark.parametrize("value, code", [(True, "ON"), (False, "OFF")])
def test_eoi_and_input_buffer(value, code):
    with expected_protocol(HP3245A, [(f"END {code}", None), (f"INBUF {code}", None)]) as inst:
        inst.eoi_enabled = value
        inst.input_buffer_enabled = value


@pytest.mark.parametrize("reply, value", [("     1", True), ("     0", False)])
def test_ready(reply, value):
    with expected_protocol(HP3245A, [("READY?", reply)]) as inst:
        assert inst.ready is value


def test_status():
    with expected_protocol(HP3245A, [("STB?", "    40")]) as inst:
        assert inst.status == Status.LOCAL | Status.ERROR


def test_check_errors():
    with expected_protocol(HP3245A, [
        ("ERRSTR?", '    61,"OUT OF RANGE --  1.2000000E+01"'),
        ("ERRSTR?", '    62,"CHANNEL MISSING --    100"'),
        ("ERRSTR?", '     0,"NO ERROR"'),
    ]) as inst:
        assert inst.check_errors() == [[61, "OUT OF RANGE --  1.2000000E+01"],
                                       [62, "CHANNEL MISSING --    100"]]


@pytest.mark.parametrize("channel, ch", [("ch_a", 0), ("ch_b", 100)])
@pytest.mark.parametrize("reply, value", [("    21", True), ("     0", False)])
def test_installed(channel, ch, reply, value):
    with expected_protocol(HP3245A, [(f"CTYPE? {ch}", reply)]) as inst:
        assert getattr(inst, channel).installed is value


@pytest.mark.parametrize("channel, ch", [("ch_a", 0), ("ch_b", 100)])
def test_channel_selected_with_use(channel, ch):
    with expected_protocol(HP3245A, [(f"USE {ch};APPLY DCV 1.5", None)]) as inst:
        getattr(inst, channel).dc_voltage = 1.5


@pytest.mark.parametrize("prop, command, value", [
    ("dc_voltage", "APPLY DCV 1.234567", 1.234567),
    ("dc_voltage", "APPLY DCV 10.00001", 10.00001),   # 10 µV resolution on the 10 V range
    ("dc_voltage", "APPLY DCV -10.25", -10.25),
    ("dc_current", "APPLY DCI 0.0021", 0.0021),
    ("dc_current", "APPLY DCI -0.1", -0.1),
    ("sine_voltage", "APPLY ACV 20", 20),
    ("sine_current", "APPLY ACI 0.2", 0.2),
    ("ramp_voltage", "APPLY RPV 0.015625", 0.015625),
    ("ramp_current", "APPLY RPI 1e-05", 1e-5),
    ("square_voltage", "APPLY SQV 2", 2),
    ("square_current", "APPLY SQI 0.001", 0.001),
])
def test_outputs(prop, command, value):
    with expected_protocol(HP3245A, [(f"USE 0;{command}", None)]) as inst:
        setattr(inst.ch_a, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("dc_voltage", 10.3), ("dc_voltage", -10.3), ("dc_current", 0.11),
    ("sine_voltage", 21), ("sine_voltage", 0.01), ("sine_current", 0.3),
    ("ramp_voltage", 0), ("square_current", 5e-6),
])
def test_outputs_out_of_range(prop, value):
    with expected_protocol(HP3245A, []) as inst, pytest.raises(ValueError):
        setattr(inst.ch_a, prop, value)


@pytest.mark.parametrize("reply, value", [
    ("DCV", "dc voltage"), ("DCI", "dc current"), ("ACV", "sine voltage"),
    ("ACI", "sine current"), ("RPV", "ramp voltage"), ("RPI", "ramp current"),
    ("SQV", "square voltage"), ("SQI", "square current"), ("WFV", "arbitrary voltage"),
    ("WFI", "arbitrary current"), ("DCMEMV", "triggered dc voltage"),
    ("DCMEMI", "triggered dc current"),
])
def test_function(reply, value):
    with expected_protocol(HP3245A, [("USE 0;APPLY?", reply)]) as inst:
        assert inst.ch_a.function_ == value


@pytest.mark.parametrize("reply, value", [(" 1.5000000E+00", 1.5), ("-1.2300000E-02", -0.0123)])
def test_output_value(reply, value):
    with expected_protocol(HP3245A, [("USE 0;OUTPUT?", reply)]) as inst:
        assert inst.ch_a.output_value == value


@pytest.mark.parametrize("prop, query, reply, value", [
    ("output_range", "RANGE?", " 1.0000000E+01", 10),
    ("autorange_enabled", "ARANGE?", " ON", True),
    ("autorange_enabled", "ARANGE?", "OFF", False),
    ("high_resolution_enabled", "DCRES?", "HIGH", True),
    ("high_resolution_enabled", "DCRES?", " LOW", False),
    ("impedance", "IMP?", "    50", 50),
    ("impedance", "IMP?", "     0", 0),
    ("terminal", "TERM?", "FRONT", "FRONT"),
    ("terminal", "TERM?", " REAR", "REAR"),
    ("terminal", "TERM?", " OPEN", "OFF"),
    ("frequency", "FREQ?", " 1.2345678E+04, 1.0000000E+03", 12345.678),
    ("duty_cycle", "DUTY?", " 2.5000000E+01", 25),
    ("dc_offset", "DCOFF?", "-2.5000000E-01", -0.25),
    ("delay", "DELAY?", " 4.0000000E-02", 0.04),
])
def test_channel_get(prop, query, reply, value):
    with expected_protocol(HP3245A, [(f"USE 0;{query}", reply)]) as inst:
        assert getattr(inst.ch_a, prop) == value


@pytest.mark.parametrize("prop, command, value", [
    ("output_range", "RANGE 0.3", 0.3),
    ("autorange_enabled", "ARANGE ON", True),
    ("autorange_enabled", "ARANGE OFF", False),
    ("high_resolution_enabled", "DCRES HIGH", True),
    ("high_resolution_enabled", "DCRES LOW", False),
    ("impedance", "IMP 50", 50),
    ("terminal", "TERM REAR", "REAR"),
    ("terminal", "TERM OPEN", "OFF"),
    ("frequency", "FREQ 999999.999", 999999.999),   # 1 mHz resolution
    ("duty_cycle", "DUTY 5", 5),
    ("dc_offset", "DCOFF -0.25", -0.25),
    ("delay", "DELAY 9.99", 9.99),
])
def test_channel_set(prop, command, value):
    with expected_protocol(HP3245A, [(f"USE 0;{command}", None)]) as inst:
        setattr(inst.ch_a, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("output_range", 21), ("impedance", 75), ("terminal", "BOTH"), ("frequency", 1.1e6),
    ("duty_cycle", 4), ("duty_cycle", 96), ("dc_offset", 11), ("delay", 10),
])
def test_channel_set_invalid(prop, value):
    with expected_protocol(HP3245A, []) as inst, pytest.raises(ValueError):
        setattr(inst.ch_a, prop, value)


def test_channel_reset():
    with expected_protocol(HP3245A, [("RESET 100", None)]) as inst:
        inst.ch_b.reset()
