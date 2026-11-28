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

import logging

import numpy as np

from pymeasure.instruments import AdapterType, Channel, Instrument, SCPIMixin
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

BOOLS = {True: 1, False: 0}
SOURCES = {"channel1": "CHAN1", "channel2": "CHAN2", "channel3": "CHAN3", "channel4": "CHAN4",
           "math": "FUNC", "external": "EXT"}


def _measure(command: str, doc: str):
    return Channel.measurement(f":MEASure:{command}? CHANnel{{ch}}", doc)


class Agilent54624AChannel(Channel):
    """An analog input channel (1 to 4) of the Agilent 54624A.

    A measurement that can't be made on the present signal (for example the frequency
    without a full period on screen) reads as 9.9e37.
    """

    display_enabled: InstrumentProperty[bool] = Channel.control(
        ":CHANnel{ch}:DISPlay?",
        ":CHANnel{ch}:DISPlay %d",
        """Control whether the channel is displayed (bool).""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    scale: InstrumentProperty[float] = Channel.control(
        ":CHANnel{ch}:SCALe?",
        ":CHANnel{ch}:SCALe %g",
        """Control the vertical scale in V/division (float strictly from 1e-3 to 5), with
        a 1:1 probe; 8 divisions make the :attr:`range`.""",
        validator=strict_range,
        values=[1e-3, 5],
    )

    range: InstrumentProperty[float] = Channel.control(
        ":CHANnel{ch}:RANGe?",
        ":CHANnel{ch}:RANGe %g",
        """Control the full-scale vertical range in V (float strictly from 8e-3 to 40),
        with a 1:1 probe.""",
        validator=strict_range,
        values=[8e-3, 40],
    )

    offset: InstrumentProperty[float] = Channel.control(
        ":CHANnel{ch}:OFFSet?",
        ":CHANnel{ch}:OFFSet %g",
        """Control the voltage at the centre of the screen in V (float strictly from -100
        to 100); the limit depends on the scale.""",
        validator=strict_range,
        values=[-100, 100],
    )

    coupling: InstrumentProperty[str] = Channel.control(
        ":CHANnel{ch}:COUPling?",
        ":CHANnel{ch}:COUPling %s",
        """Control the input coupling (str strictly ``AC``, ``DC`` or ``GND``).""",
        validator=strict_discrete_set,
        values=["AC", "DC", "GND"],
        cast=str,
    )

    bandwidth_limit_enabled: InstrumentProperty[bool] = Channel.control(
        ":CHANnel{ch}:BWLimit?",
        ":CHANnel{ch}:BWLimit %d",
        """Control whether the 20 MHz bandwidth limit is on (bool).""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    inverted: InstrumentProperty[bool] = Channel.control(
        ":CHANnel{ch}:INVert?",
        ":CHANnel{ch}:INVert %d",
        """Control whether the channel is displayed inverted (bool).""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    probe_attenuation: InstrumentProperty[float] = Channel.control(
        ":CHANnel{ch}:PROBe?",
        ":CHANnel{ch}:PROBe %g",
        """Control the probe attenuation ratio (float strictly from 0.1 to 1000).""",
        validator=strict_range,
        values=[0.1, 1000],
    )

    label: InstrumentProperty[str] = Channel.control(
        ":CHANnel{ch}:LABel?",
        ':CHANnel{ch}:LABel "%s"',
        """Control the channel label (str of up to 6 ASCII characters).""",
        validator=lambda v, _: str(v)[:6],
        values=None,
        cast=str,
        get_process=lambda v: v.strip('"'),
    )

    frequency = _measure("FREQuency", """Measure the frequency in Hz (float).""")
    period = _measure("PERiod", """Measure the period in s (float).""")
    voltage_pp = _measure("VPP", """Measure the peak-to-peak voltage in V (float).""")
    voltage_max = _measure("VMAX", """Measure the maximum voltage in V (float).""")
    voltage_min = _measure("VMIN", """Measure the minimum voltage in V (float).""")
    voltage_rms = _measure("VRMS", """Measure the rms voltage (dc included) in V (float).""")
    voltage_average = _measure("VAVerage", """Measure the average voltage in V (float).""")
    voltage_amplitude = _measure("VAMPlitude", """Measure top minus base voltage in V
        (float).""")
    duty_cycle = _measure("DUTYcycle", """Measure the duty cycle in % (float).""")
    rise_time = _measure("RISEtime", """Measure the rise time in s (float).""")
    fall_time = _measure("FALLtime", """Measure the fall time in s (float).""")
    positive_width = _measure("PWIDth", """Measure the positive pulse width in s (float).""")
    negative_width = _measure("NWIDth", """Measure the negative pulse width in s (float).""")
    counter_frequency = _measure("COUNter", """Measure the frequency with the hardware counter
        in Hz (float).""")


class Agilent54624A(SCPIMixin, Instrument):
    """Control the Agilent 54624A (54620 series) 4-channel oscilloscope.

    The channels are :attr:`ch_1` to :attr:`ch_4`, with their settings and automatic
    measurements. :meth:`download_waveform` acquires and returns a waveform in V.

    .. code-block:: python

        scope = Agilent54624A("GPIB::8")
        scope.reset()
        scope.autoscale()
        print(scope.ch_1.frequency, scope.ch_1.voltage_pp)
        time, volts = scope.download_waveform("channel1", points=1000)
    """

    ch_1 = Instrument.ChannelCreator(Agilent54624AChannel, 1)
    ch_2 = Instrument.ChannelCreator(Agilent54624AChannel, 2)
    ch_3 = Instrument.ChannelCreator(Agilent54624AChannel, 3)
    ch_4 = Instrument.ChannelCreator(Agilent54624AChannel, 4)

    def __init__(self, adapter: AdapterType, name: str = "Agilent 54624A", **kwargs):
        # autoscale and a 2000 point binary transfer take a few seconds
        kwargs.setdefault("timeout", 20000)
        super().__init__(adapter, name, **kwargs)

    complete: InstrumentProperty[str] = Instrument.measurement(
        "*OPC?",
        """Get "1" once all pending operations are complete (str). The scope replies
        "+1".""",
        cast=str,
        get_process=lambda v: str(int(v)),
    )

    timebase_range: InstrumentProperty[float] = Instrument.control(
        ":TIMebase:RANGe?",
        ":TIMebase:RANGe %g",
        """Control the full-scale horizontal time in s (float strictly from 50e-9 to
        500); 10 divisions.""",
        validator=strict_range,
        values=[50e-9, 500],
    )

    timebase_scale: InstrumentProperty[float] = Instrument.control(
        ":TIMebase:SCALe?",
        ":TIMebase:SCALe %g",
        """Control the horizontal scale in s/division (float strictly from 5e-9 to 50).""",
        validator=strict_range,
        values=[5e-9, 50],
    )

    timebase_position: InstrumentProperty[float] = Instrument.control(
        ":TIMebase:POSition?",
        ":TIMebase:POSition %g",
        """Control the time from the trigger to the reference point in s (float).""",
    )

    timebase_reference: InstrumentProperty[str] = Instrument.control(
        ":TIMebase:REFerence?",
        ":TIMebase:REFerence %s",
        """Control where the trigger is on screen (str strictly ``LEFT``, ``CENT`` or
        ``RIGH``).""",
        validator=strict_discrete_set,
        values=["LEFT", "CENT", "RIGH"],
        cast=str,
    )

    timebase_mode: InstrumentProperty[str] = Instrument.control(
        ":TIMebase:MODE?",
        ":TIMebase:MODE %s",
        """Control the timebase mode (str strictly ``MAIN``, ``WIND``, ``XY`` or ``ROLL``).
        :meth:`digitize` and :meth:`download_waveform` need ``MAIN``.""",
        validator=strict_discrete_set,
        values=["MAIN", "WIND", "XY", "ROLL"],
        cast=str,
    )

    trigger_source: InstrumentProperty[str] = Instrument.control(
        ":TRIGger:SOURce?",
        ":TRIGger:SOURce %s",
        """Control the edge trigger source (str strictly ``channel1`` to ``channel4`` or
        ``external``).""",
        validator=strict_discrete_set,
        values={k: v for k, v in SOURCES.items() if k != "math"},
        map_values=True,
        cast=str,
    )

    trigger_level: InstrumentProperty[float] = Instrument.control(
        ":TRIGger:LEVel?",
        ":TRIGger:LEVel %g",
        """Control the edge trigger level in V (float); within 0.75 of the source's full
        scale.""",
    )

    trigger_slope: InstrumentProperty[str] = Instrument.control(
        ":TRIGger:SLOPe?",
        ":TRIGger:SLOPe %s",
        """Control the edge trigger slope (str strictly ``POS`` or ``NEG``).""",
        validator=strict_discrete_set,
        values=["POS", "NEG"],
        cast=str,
    )

    trigger_sweep: InstrumentProperty[str] = Instrument.control(
        ":TRIGger:SWEep?",
        ":TRIGger:SWEep %s",
        """Control the trigger sweep (str strictly ``AUTO``, ``NORM`` or ``AUTL`` (auto
        level)).""",
        validator=strict_discrete_set,
        values=["AUTO", "NORM", "AUTL"],
        cast=str,
    )

    trigger_coupling: InstrumentProperty[str] = Instrument.control(
        ":TRIGger:COUPling?",
        ":TRIGger:COUPling %s",
        """Control the trigger coupling (str strictly ``AC``, ``DC`` or ``LF``).""",
        validator=strict_discrete_set,
        values=["AC", "DC", "LF"],
        cast=str,
    )

    trigger_holdoff: InstrumentProperty[float] = Instrument.control(
        ":TRIGger:HOLDoff?",
        ":TRIGger:HOLDoff %g",
        """Control the trigger holdoff in s (float strictly from 60e-9 to 10).""",
        validator=strict_range,
        values=[60e-9, 10],
    )

    acquisition_type: InstrumentProperty[str] = Instrument.control(
        ":ACQuire:TYPE?",
        ":ACQuire:TYPE %s",
        """Control the acquisition type (str strictly ``NORM``, ``AVER`` or ``PEAK``).""",
        validator=strict_discrete_set,
        values=["NORM", "AVER", "PEAK"],
        cast=str,
    )

    acquisition_count: InstrumentProperty[int] = Instrument.control(
        ":ACQuire:COUNt?",
        ":ACQuire:COUNt %d",
        """Control the number of averages (int strictly from 1 to 16383).""",
        validator=strict_range,
        values=[1, 16383],
        cast=int,
    )

    sample_rate: InstrumentProperty[float] = Instrument.measurement(
        ":ACQuire:SRATe?",
        """Get the sample rate in samples/s (float).""",
    )

    def run(self) -> None:
        """Start acquiring continuously."""
        self.write(":RUN")

    def stop(self) -> None:
        """Stop acquiring."""
        self.write(":STOP")

    def single(self) -> None:
        """Acquire once."""
        self.write(":SINGle")

    def autoscale(self) -> None:
        """Set up the channels, timebase and trigger for the signals present."""
        self.write(":AUToscale")

    def digitize(self, *sources: str) -> None:
        """Acquire once on the sources (``channel1`` to ``channel4`` or ``math``) and stop.

        Waits for the acquisition: further commands wait until it is done."""
        for s in sources:
            strict_discrete_set(s, SOURCES)
        self.write(":DIGitize " + ",".join(SOURCES[s] for s in sources))

    def waveform_preamble(self) -> dict:
        """Get the scaling of the waveform data: a dict with ``format``, ``type``,
        ``points``, ``count``, ``xincrement``, ``xorigin``, ``xreference``,
        ``yincrement``, ``yorigin`` and ``yreference``."""
        keys = ("format", "type", "points", "count", "xincrement", "xorigin", "xreference",
                "yincrement", "yorigin", "yreference")
        return dict(zip(keys, self.values(":WAVeform:PREamble?")))

    def download_waveform(self, source: str = "channel1", points: int = 1000,
                          digitize: bool = True) -> tuple:
        """Acquire a waveform (unless ``digitize`` is False) and return it.

        :param source: ``channel1`` to ``channel4`` or ``math``.
        :param points: 100, 250, 500, 1000 or 2000.
        :param digitize: acquire it now with :meth:`digitize`; otherwise the last one.
        :return: (time in s, values in V) as numpy arrays.
        """
        strict_discrete_set(points, [100, 250, 500, 1000, 2000])
        strict_discrete_set(source, SOURCES)
        if digitize:
            self.digitize(source)
        self.write(f":WAVeform:SOURce {SOURCES[source]};:WAVeform:FORMat BYTE;"
                   f":WAVeform:UNSigned 1;:WAVeform:POINts {points:d}")
        p = self.waveform_preamble()
        # IEEE 488.2 block: "#8" and 8 digits of length, then the bytes and LF
        data = self.binary_values(":WAVeform:DATA?", header_bytes=10, termination_bytes=1,
                                  dtype=np.uint8)
        index = np.arange(len(data))
        time = (index - p["xreference"]) * p["xincrement"] + p["xorigin"]
        volts = (data.astype(float) - p["yreference"]) * p["yincrement"] + p["yorigin"]
        return time, volts
