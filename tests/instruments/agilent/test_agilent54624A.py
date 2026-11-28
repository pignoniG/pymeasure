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

import numpy as np
import pytest

from pymeasure.instruments.agilent import Agilent54624A
from pymeasure.test import expected_protocol

# replies as the scope sends them
PREAMBLE = ("+0,+0,+4,+1,+1.00000E-06,-1.00000000000000E-003,+0,+1.56250E-02,"
            "-9.06000E-01,+128")


def test_id_and_complete():
    with expected_protocol(Agilent54624A, [
        ("*IDN?", "AGILENT TECHNOLOGIES,54624A,MY40003044,A.02.31"),
        ("*OPC?", "+1"),
    ]) as inst:
        assert inst.id == "AGILENT TECHNOLOGIES,54624A,MY40003044,A.02.31"
        assert inst.complete == "1"


def test_check_errors():
    with expected_protocol(Agilent54624A, [("SYST:ERR?", '+0,"No error"')]) as inst:
        assert inst.check_errors() == []


@pytest.mark.parametrize("prop, query, reply, value", [
    ("display_enabled", ":CHANnel2:DISPlay?", "1", True),
    ("scale", ":CHANnel2:SCALe?", "+500E-03", 0.5),
    ("range", ":CHANnel2:RANGe?", "+4.00E+00", 4),
    ("offset", ":CHANnel2:OFFSet?", "-906E-03", -0.906),
    ("coupling", ":CHANnel2:COUPling?", "DC", "DC"),
    ("bandwidth_limit_enabled", ":CHANnel2:BWLimit?", "0", False),
    ("inverted", ":CHANnel2:INVert?", "0", False),
    ("probe_attenuation", ":CHANnel2:PROBe?", "+1.0E+00", 1),
    ("label", ":CHANnel2:LABel?", '"2"', "2"),
    ("frequency", ":MEASure:FREQuency? CHANnel2", "+1.00000E+03", 1000),
    ("voltage_pp", ":MEASure:VPP? CHANnel2", "+63E-03", 0.063),
    ("voltage_rms", ":MEASure:VRMS? CHANnel2", "+11.5221E-03", 0.0115221),
    ("counter_frequency", ":MEASure:COUNter? CHANnel2", "+99E+36", 9.9e37),
])
def test_channel_get(prop, query, reply, value):
    with expected_protocol(Agilent54624A, [(query, reply)]) as inst:
        assert getattr(inst.ch_2, prop) == pytest.approx(value) if isinstance(value, float) \
            else getattr(inst.ch_2, prop) == value


@pytest.mark.parametrize("prop, command, value", [
    ("display_enabled", ":CHANnel3:DISPlay 0", False),
    ("scale", ":CHANnel3:SCALe 0.01", 0.01),
    ("range", ":CHANnel3:RANGe 40", 40),
    ("offset", ":CHANnel3:OFFSet -1.5", -1.5),
    ("coupling", ":CHANnel3:COUPling AC", "AC"),
    ("bandwidth_limit_enabled", ":CHANnel3:BWLimit 1", True),
    ("inverted", ":CHANnel3:INVert 1", True),
    ("probe_attenuation", ":CHANnel3:PROBe 10", 10),
    ("label", ':CHANnel3:LABel "SIGNAL"', "SIGNAL_TOO_LONG"),
])
def test_channel_set(prop, command, value):
    with expected_protocol(Agilent54624A, [(command, None)]) as inst:
        setattr(inst.ch_3, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("scale", 10), ("range", 1e-3), ("coupling", "LF"), ("probe_attenuation", 0.01),
])
def test_channel_set_invalid(prop, value):
    with expected_protocol(Agilent54624A, []) as inst, pytest.raises(ValueError):
        setattr(inst.ch_1, prop, value)


@pytest.mark.parametrize("prop, query, reply, value", [
    ("timebase_range", ":TIMebase:RANGe?", "+2.00E-03", 2e-3),
    ("timebase_scale", ":TIMebase:SCALe?", "+200E-06", 200e-6),
    ("timebase_position", ":TIMebase:POSition?", "+0.0E+00", 0),
    ("timebase_reference", ":TIMebase:REFerence?", "CENT", "CENT"),
    ("timebase_mode", ":TIMebase:MODE?", "MAIN", "MAIN"),
    ("trigger_source", ":TRIGger:SOURce?", "CHAN2", "channel2"),
    ("trigger_level", ":TRIGger:LEVel?", "+78E-03", 0.078),
    ("trigger_slope", ":TRIGger:SLOPe?", "POS", "POS"),
    ("trigger_sweep", ":TRIGger:SWEep?", "AUTO", "AUTO"),
    ("trigger_coupling", ":TRIGger:COUPling?", "DC", "DC"),
    ("trigger_holdoff", ":TRIGger:HOLDoff?", "+60E-09", 60e-9),
    ("acquisition_type", ":ACQuire:TYPE?", "NORM", "NORM"),
    ("acquisition_count", ":ACQuire:COUNt?", "8", 8),
    ("sample_rate", ":ACQuire:SRATe?", "100000000", 100e6),
])
def test_get(prop, query, reply, value):
    with expected_protocol(Agilent54624A, [(query, reply)]) as inst:
        assert getattr(inst, prop) == pytest.approx(value) if isinstance(value, float) \
            else getattr(inst, prop) == value


@pytest.mark.parametrize("prop, command, value", [
    ("timebase_range", ":TIMebase:RANGe 0.001", 1e-3),
    ("timebase_scale", ":TIMebase:SCALe 5e-09", 5e-9),
    ("timebase_reference", ":TIMebase:REFerence LEFT", "LEFT"),
    ("timebase_mode", ":TIMebase:MODE ROLL", "ROLL"),
    ("trigger_source", ":TRIGger:SOURce EXT", "external"),
    ("trigger_level", ":TRIGger:LEVel -0.25", -0.25),
    ("trigger_slope", ":TRIGger:SLOPe NEG", "NEG"),
    ("trigger_sweep", ":TRIGger:SWEep NORM", "NORM"),
    ("trigger_holdoff", ":TRIGger:HOLDoff 0.001", 1e-3),
    ("acquisition_type", ":ACQuire:TYPE AVER", "AVER"),
    ("acquisition_count", ":ACQuire:COUNt 64", 64),
])
def test_set(prop, command, value):
    with expected_protocol(Agilent54624A, [(command, None)]) as inst:
        setattr(inst, prop, value)


def test_commands():
    with expected_protocol(Agilent54624A, [(":RUN", None), (":STOP", None), (":SINGle", None),
                                           (":AUToscale", None),
                                           (":DIGitize CHAN1,CHAN3", None)]) as inst:
        inst.run()
        inst.stop()
        inst.single()
        inst.autoscale()
        inst.digitize("channel1", "channel3")


def test_download_waveform():
    data = bytes([128, 129, 127, 192])
    with expected_protocol(Agilent54624A, [
        ((":WAVeform:SOURce CHAN2;:WAVeform:FORMat BYTE;:WAVeform:UNSigned 1;"
          ":WAVeform:POINts 100"), None),
        (":WAVeform:PREamble?", PREAMBLE),
        (":WAVeform:DATA?", b"#800000004" + data + b"\n"),
    ]) as inst:
        time, volts = inst.download_waveform("channel2", points=100, digitize=False)
    assert time == pytest.approx([-1e-3, -1e-3 + 1e-6, -1e-3 + 2e-6, -1e-3 + 3e-6])
    assert volts == pytest.approx(-0.906 + 0.015625 * np.array([0, 1, -1, 64]))


def test_download_waveform_invalid():
    with expected_protocol(Agilent54624A, []) as inst:
        with pytest.raises(ValueError):
            inst.download_waveform(points=300)
        with pytest.raises(ValueError):
            inst.download_waveform(source="channel5")
