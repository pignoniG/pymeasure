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

from pymeasure.instruments.hp import HP6634B
from pymeasure.instruments.hp.hp6634b import OperationStatus, QuestionableStatus
from pymeasure.test import expected_protocol

# replies as the supply sends them


def test_id_and_complete():
    with expected_protocol(HP6634B, [("*IDN?", "HEWLETT-PACKARD,6634B,0,A.00.07"),
                                     ("*OPC?", "+1")]) as inst:
        assert inst.id == "HEWLETT-PACKARD,6634B,0,A.00.07"
        assert inst.complete == "1"


@pytest.mark.parametrize("prop, query, reply, value", [
    ("voltage_setpoint", "VOLT?", "0.0E+0", 0),
    ("current_limit", "CURR?", "1.02380E-1", 0.10238),
    ("output_enabled", "OUTP?", "0", False),
    ("voltage", "MEAS:VOLT?", "2.01297E+0", 2.01297),
    ("current", "MEAS:CURR?", "-4.32103E-5", -4.32103e-5),
    ("current_range", "SENS:CURR:RANG?", "1.02380E+0", 1.0238),
    ("ovp_level", "VOLT:PROT?", "1.10000E+2", 110),
    ("current_protection_enabled", "CURR:PROT:STAT?", "0", False),
    ("protection_delay", "OUTP:PROT:DEL?", "8.00000E-2", 0.08),
    ("display_enabled", "DISP?", "1", True),
])
def test_get(prop, query, reply, value):
    with expected_protocol(HP6634B, [(query, reply)]) as inst:
        assert getattr(inst, prop) == pytest.approx(value)


@pytest.mark.parametrize("prop, command, value", [
    ("voltage_setpoint", "VOLT 4.2", 4.2),
    ("voltage_setpoint", "VOLT 102.38", 102.38),
    ("current_limit", "CURR 0.5", 0.5),
    ("output_enabled", "OUTP 1", True),
    ("current_range", "SENS:CURR:RANG 0.02", 0.02),
    ("ovp_level", "VOLT:PROT 12", 12),
    ("current_protection_enabled", "CURR:PROT:STAT 1", True),
    ("protection_delay", "OUTP:PROT:DEL 0.5", 0.5),
    ("display_enabled", "DISP 0", False),
])
def test_set(prop, command, value):
    with expected_protocol(HP6634B, [(command, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("voltage_setpoint", 103), ("voltage_setpoint", -1), ("current_limit", 1.1),
    ("ovp_level", 111), ("current_range", 2),
])
def test_set_invalid(prop, value):
    with expected_protocol(HP6634B, []) as inst, pytest.raises(ValueError):
        setattr(inst, prop, value)


def test_status():
    with expected_protocol(HP6634B, [("STAT:QUES:COND?", "+3"),
                                     ("STAT:OPER:COND?", "+256")]) as inst:
        assert inst.questionable_status == QuestionableStatus.OVERVOLTAGE | \
            QuestionableStatus.OVERCURRENT
        assert inst.operation_status == OperationStatus.CONSTANT_VOLTAGE


def test_clear_protection():
    with expected_protocol(HP6634B, [("OUTP:PROT:CLE", None)]) as inst:
        inst.clear_protection()
