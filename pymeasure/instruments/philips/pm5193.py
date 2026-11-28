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
import re
from enum import IntFlag

from pymeasure.adapters.visa import visa_resource
from pymeasure.instruments import AdapterType, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

# headers of the learn string (IS?), longest first so that F doesn't match FF, FM, ...
_HEADERS = ("MO", "MA", "MF", "BS", "BC", "GC", "SS", "SC", "WS", "WT", "WQ", "WH", "RP", "RN",
            "PP", "PN", "AC", "LA", "LR", "LL", "LD", "FM", "FD", "FF", "FS", "LM", "TS", "NB",
            "NO", "F")
_FIELD = re.compile("(" + "|".join(_HEADERS) + r")([-+]?[\d.]*(?:E[-+]?\d+)?)")


def _fields(setting: str) -> dict:
    """Split a learn string (``MOF1E3WSLD0LA1AC1``) into {header: value string}."""
    return {h: v for h, v in _FIELD.findall(setting)}


def _number(header: str):
    """get_process returning the value of `header` in the learn string, or None."""
    def process(setting):
        value = _fields(setting).get(header)
        return float(value) if value else None
    return process


class Status(IntFlag):
    """Status byte of the PM 5193, as read by a serial poll."""

    INCOMPATIBLE_PARAMETERS = 1
    OUT_OF_RANGE = 2
    SYNTAX_ERROR = 4
    BUSY = 16  #: a sweep or burst is running
    ERROR = 32
    SERVICE_REQUEST = 64


ERRORS = Status.INCOMPATIBLE_PARAMETERS | Status.OUT_OF_RANGE | Status.SYNTAX_ERROR | Status.ERROR


class PM5193(Instrument):
    """Control the Philips PM 5193 programmable synthesizer / function generator.

    It makes 0.1 mHz to 50 MHz sine, triangle, square, haversine, sawtooth and pulse
    waveforms with AM, FM, gate, sweep and burst modulation. Settings are read back from
    the instrument's learn string (``IS?``); a setting the instrument doesn't report
    in its present mode reads as None. Errors are reported in the status byte, see
    :meth:`check_errors`.

    The generator ends its replies with CR LF but without EOI, sometimes followed by a
    stray byte; :meth:`read` keeps the text up to the CR LF.

    .. code-block:: python

        generator = PM5193("GPIB::20")
        generator.shape = "sine"
        generator.frequency = 1e3
        generator.amplitude = 1         # V peak-to-peak, open circuit
        generator.output_enabled = True
        generator.check_errors()
    """

    SHAPES = {"sine": "WS", "triangle": "WT", "square": "WQ", "haversine": "WH",
              "ramp up": "RP", "ramp down": "RN", "positive pulse": "PP", "negative pulse": "PN"}
    MODULATIONS = {
        "off": "MO",
        "am internal": "MA1", "am external": "MA2",
        "fm internal": "MF1", "fm external": "MF2",
        "gate internal": "GC1", "gate external": "GC2",
        "linear sweep": "SC3", "log sweep": "SC4",
        "single linear sweep": "SS3", "single log sweep": "SS4",
        "burst internal": "BC1", "burst external": "BC2",
    }

    def __init__(self, adapter: AdapterType, name: str = "Philips PM 5193", **kwargs):
        # replies can carry a stray byte above 127 after the CR LF
        for interface in ("gpib", "tcpip"):
            kwargs[interface] = {"encoding": "latin-1", **kwargs.get(interface, {})}
        super().__init__(adapter, name, **kwargs)

    def read(self, **kwargs) -> str:
        """Read a reply up to its CR LF, without the stray bytes that may follow."""
        reply = super().read(**kwargs).split("\r\n")[0]
        return "".join(c for c in reply if " " <= c < "\x7f")

    id: InstrumentProperty[str] = Instrument.measurement(
        "ID?",
        """Get the model and firmware version (str), for example ``PM5193/V2.5``.""",
        cast=str,
    )

    learn_string: InstrumentProperty[str] = Instrument.measurement(
        "IS?",
        """Get the complete setting as a learn string (str), for example
        ``MOF1E3WSLD0LA1AC1``. Writing it back restores the setting.""",
        cast=str,
    )

    shape: InstrumentProperty[str] = Instrument.control(
        "IS?",
        "%s",
        """Control the waveform (str strictly in :attr:`SHAPES`).""",
        validator=strict_discrete_set,
        values=SHAPES,
        map_values=True,
        cast=str,
        get_process=lambda s: next((h for h in _fields(s) if h in PM5193.SHAPES.values()), None),
    )

    frequency: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "F%.8g",
        """Control the frequency in Hz (float strictly from 1e-4 to 50e6), and the start
        frequency of a sweep.

        Triangle and haversine go up to 200 kHz and 50 kHz, sawtooth to 20 kHz; 8 digits
        are used.""",
        validator=strict_range,
        values=[1e-4, 50e6],
        cast=str,
        get_process=_number("F"),
    )

    amplitude: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "LA%.4g",
        """Control the peak-to-peak amplitude in V (float strictly from 0 to 20).

        This is the open circuit voltage: into 50 Ohm it is half. Sawtooth, haversine
        and pulses go up to 10 V. Reads None if the amplitude was set in another unit.""",
        validator=strict_range,
        values=[0, 20],
        set_process=lambda v: round(v, 3),
        cast=str,
        get_process=_number("LA"),
    )

    amplitude_rms: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "LR%.4g",
        """Control the rms amplitude in V (float strictly from 0 to 7), open circuit.

        Reads None if the amplitude was set in another unit.""",
        validator=strict_range,
        values=[0, 7],
        set_process=lambda v: round(v, 3),
        cast=str,
        get_process=_number("LR"),
    )

    amplitude_dbm: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "LL%d",
        """Control the level in dBm into 50 Ohm (int strictly from -45 to 24).

        Reads None if the amplitude was set in another unit.""",
        validator=strict_range,
        values=[-45, 24],
        set_process=round,
        cast=str,
        get_process=_number("LL"),
    )

    offset: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "LD%.4g",
        """Control the DC offset in V (float strictly from -10 to 10), open circuit.""",
        validator=strict_range,
        values=[-10, 10],
        set_process=lambda v: round(v, 2),
        cast=str,
        get_process=_number("LD"),
    )

    output_enabled: InstrumentProperty[bool] = Instrument.control(
        "IS?",
        "AC%d",
        """Control whether the AC part of the output is on (bool). The DC offset stays.""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=str,
        get_process=lambda s: int(float(_fields(s).get("AC", "1"))),
    )

    modulation: InstrumentProperty[str] = Instrument.control(
        "IS?",
        "%s",
        """Control the modulation mode (str strictly in :attr:`MODULATIONS`).

        Internal AM, FM and gate use :attr:`modulation_frequency`, AM :attr:`am_depth`,
        FM :attr:`fm_deviation`, a sweep runs from :attr:`frequency` to
        :attr:`sweep_stop_frequency` in :attr:`sweep_time`, and a burst has
        :attr:`burst_on_cycles` and :attr:`burst_off_cycles`.""",
        validator=strict_discrete_set,
        values=MODULATIONS,
        map_values=True,
        cast=str,
        # the learn string starts with MO, then gives the active mode, if any, at the end
        get_process=lambda s: ([h + str(int(float(v))) for h, v in _FIELD.findall(s)
                                if h in ("MA", "MF", "GC", "SC", "SS", "BC", "BS") and v]
                               or ["MO"])[-1],
    )

    modulation_frequency: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "FM%d",
        """Control the internal AM, FM and gate modulation frequency in Hz (float strictly
        from 10 to 200e3). The resolution is 10 Hz to 1 kHz depending on the value.""",
        validator=strict_range,
        values=[10, 200e3],
        set_process=round,
        cast=str,
        get_process=_number("FM"),
    )

    am_depth: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "LM%d",
        """Control the AM depth in % (int strictly from 0 to 100).""",
        validator=strict_range,
        values=[0, 100],
        set_process=round,
        cast=str,
        get_process=_number("LM"),
    )

    fm_deviation: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "FD%d",
        """Control the FM frequency deviation in Hz (float strictly from 10e3 to 200e3).

        FM needs a carrier frequency from 2 to 50 MHz.""",
        validator=strict_range,
        values=[10e3, 200e3],
        set_process=round,
        cast=str,
        get_process=_number("FD"),
    )

    sweep_stop_frequency: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "FF%.8g",
        """Control the stop frequency of a sweep in Hz (float strictly from 1e-3 to 50e6).
        The start frequency is :attr:`frequency`.""",
        validator=strict_range,
        values=[1e-3, 50e6],
        cast=str,
        get_process=_number("FF"),
    )

    sweep_time: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "TS%.3g",
        """Control the sweep time in s (float strictly from 0.01 to 999).""",
        validator=strict_range,
        values=[0.01, 999],
        cast=str,
        get_process=_number("TS"),
    )

    burst_on_cycles: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "NB%d",
        """Control the number of signal periods in a burst (int strictly from 1 to 200).""",
        validator=strict_range,
        values=[1, 200],
        cast=str,
        get_process=_number("NB"),
    )

    burst_off_cycles: InstrumentProperty[float | None] = Instrument.control(
        "IS?",
        "NO%d",
        """Control the number of suppressed periods between bursts (int strictly from 1
        to 200).""",
        validator=strict_range,
        values=[1, 200],
        cast=str,
        get_process=_number("NO"),
    )

    def store(self, register: int) -> None:
        """Store the present setting in register 1 to 9."""
        strict_range(register, [1, 9])
        self.write(f"RL{register:d}")

    def recall(self, register: int) -> None:
        """Recall the setting in register 1 to 9, or 0 for the last local setting."""
        strict_range(register, [0, 9])
        self.write(f"RR{register:d}")

    @property
    def status(self) -> Status:
        """Get the status byte (:class:`Status`) by a serial poll."""
        return Status(visa_resource(self.adapter).read_stb() & 0x7F)

    def check_errors(self) -> list:
        """Read the error bits of the status byte and log them.

        Reading the status byte clears it.

        :return: List of the :class:`Status` error flags that were set.
        """
        status = self.status
        errors = [flag for flag in Status if flag & ERRORS & status]
        for flag in errors:
            log.error(f"{self.name}: {flag.name}")
        return errors
