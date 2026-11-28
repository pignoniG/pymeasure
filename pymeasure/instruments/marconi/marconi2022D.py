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

from pymeasure.adapters.visa import visa_resource
from pymeasure.instruments import AdapterType, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

#: error numbers in the status byte (bits 0 to 4)
ERRORS = {
    1: "request outside limits", 2: "incorrect key code sequence", 3: "too many digits",
    4: "incorrect unit", 5: "reverse power protection tripped", 6: "RAM check failure",
    7: "EAROM checksum failure", 8: "EPROM checksum failure",
    9: "external modulation outside ALC range (low)",
    10: "external modulation outside ALC range (high)",
    11: "external standard selected but not applied", 12: "external standard not locking",
    13: "latch write error", 14: "EAROM write error", 15: "EAROM recall error",
    16: "GPIB bus error", 17: "unrecognized GPIB mnemonic or character",
    18: "attempt to write to a protected store",
}

#: internal modulation oscillator frequencies in Hz and their codes
OSCILLATOR = {400: "F1", 1000: "F3", 3000: "F4"}

_SCALE = {"MZ": 1e6, "KZ": 1e3, "HZ": 1, "VL": 1, "MV": 1e-3, "UV": 1e-6, "DB": 1, "PC": 1,
          "RD": 1}
# value and unit of a query reply, e.g. "  CF 1000.000MZIS", "  LV-127.0DBC1", "  FM  0.KZM0IM  F3"
_VALUE = re.compile(r"(?:CF|LV|FM|AM|PM)\s*(-?)\s*([\d.]+)\s*(MZ|KZ|HZ|VL|MV|UV|DB|PC|RD)")


def _value(reply: str) -> float:
    """The value of a query reply, in Hz, V, dB, % or rad."""
    m = _VALUE.search(reply)
    if not m:
        raise ValueError(f"unexpected reply {reply!r}")
    sign, number, unit = m.groups()
    return float(sign + number) * _SCALE[unit]


def _flag(*codes: str):
    """get_process returning which of `codes` (e.g. "M0", "M1") is in a reply."""
    def process(reply: str):
        return next((c for c in codes if c in reply[4:]), None)
    return process


def _switch(letter: str):
    """get_process returning 1 if `letter` + "1" (e.g. "M1", "C1") is in a reply, else 0."""
    def process(reply: str) -> int:
        return int(f"{letter}1" in reply[4:])
    return process


class Marconi2022D(Instrument):
    """Control the Marconi Instruments 2022D AM/FM signal generator, 10 kHz to 1 GHz.

    The generator is programmed with two-letter codes; each setting is read back by a
    query of its function (``CF QU`` and so on). AM, FM and phase modulation each have
    their own source and internal oscillator frequency. Errors are reported in the status
    byte, see :meth:`check_errors`. The RF level is in dB of the level units set on the
    instrument (second function 14), dBm unless changed.

    .. code-block:: python

        generator = Marconi2022D("GPIB::2")
        generator.reset()                   # device clear: 1 GHz, -127 dBm, no modulation
        generator.frequency = 10e6
        generator.level = -10               # dBm
        generator.rf_enabled = True
        generator.am_depth = 30
        generator.am_enabled = True
        generator.check_errors()
    """

    def __init__(self, adapter: AdapterType, name: str = "Marconi 2022D", **kwargs):
        super().__init__(adapter, name, **kwargs)

    id: InstrumentProperty[str] = Instrument.measurement(
        "SF11 QU",
        """Get the identity (str): type, software issue and serial number.""",
        cast=str,
        get_process=lambda v: " ".join(v.split()),
    )

    frequency: InstrumentProperty[float] = Instrument.control(
        "CF QU",
        "CF %.7g MZ",
        """Control the carrier frequency in Hz (float strictly from 10e3 to 1e9).

        The resolution is 10 Hz up to 100 MHz and 100 Hz above.""",
        validator=strict_range,
        values=[10e3, 1e9],
        set_process=lambda v: v / 1e6,
        cast=str,
        get_process=_value,
    )

    level: InstrumentProperty[float] = Instrument.control(
        "LV QU",
        "LV %.1f DB",
        """Control the RF level in dB of the instrument's level units, dBm by default
        (float strictly from -127 to 13).

        With AM the maximum goes down to +7 dBm at full depth.""",
        validator=strict_range,
        values=[-127, 13],
        cast=str,
        get_process=_value,
    )

    rf_enabled: InstrumentProperty[bool] = Instrument.control(
        "LV QU",
        "LV C%d",
        """Control whether the carrier is on (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=str,
        get_process=_switch("C"),
    )

    am_depth: InstrumentProperty[float] = Instrument.control(
        "AM QU",
        "AM %.1f PC",
        """Control the AM depth in % (float strictly from 0 to 99.5), in 0.5 % steps.""",
        validator=strict_range,
        values=[0, 99.5],
        cast=str,
        get_process=_value,
    )

    fm_deviation: InstrumentProperty[float] = Instrument.control(
        "FM QU",
        "FM %.3g KZ",
        """Control the FM peak deviation in Hz (float strictly from 0 to 999e3), 3 digits.""",
        validator=strict_range,
        values=[0, 999e3],
        set_process=lambda v: v / 1e3,
        cast=str,
        get_process=_value,
    )

    pm_deviation: InstrumentProperty[float] = Instrument.control(
        "PM QU",
        "PM %.2f RD",
        """Control the phase modulation peak deviation in rad (float strictly from 0 to
        9.99).""",
        validator=strict_range,
        values=[0, 9.99],
        cast=str,
        get_process=_value,
    )

    am_enabled: InstrumentProperty[bool] = Instrument.control(
        "AM QU",
        "AM M%d",
        """Control whether AM is on (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=str,
        get_process=_switch("M"),
    )

    fm_enabled: InstrumentProperty[bool] = Instrument.control(
        "FM QU",
        "FM M%d",
        """Control whether FM is on (bool). FM and phase modulation exclude each other.""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=str,
        get_process=_switch("M"),
    )

    pm_enabled: InstrumentProperty[bool] = Instrument.control(
        "PM QU",
        "PM M%d",
        """Control whether phase modulation is on (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=str,
        get_process=_switch("M"),
    )

    am_source: InstrumentProperty[str | None] = Instrument.control(
        "AM QU",
        "AM %s",
        """Control the AM source (str strictly ``internal`` or ``external``, the
        rear MOD IN socket).""",
        validator=strict_discrete_set,
        values={"internal": "IM", "external": "XM"},
        map_values=True,
        cast=str,
        get_process=_flag("IM", "XM"),
    )

    am_modulation_frequency: InstrumentProperty[int | None] = Instrument.control(
        "AM QU",
        "AM %s",
        """Control the internal oscillator frequency for AM in Hz (int strictly 400,
        1000 or 3000). Reads None with an external source.""",
        validator=strict_discrete_set,
        values=list(OSCILLATOR),
        set_process=lambda v: OSCILLATOR[v],
        cast=str,
        get_process=lambda v: {c: f for f, c in OSCILLATOR.items()}.get(
            _flag("F1", "F3", "F4")(v) or ""),
    )

    fm_source: InstrumentProperty[str | None] = Instrument.control(
        "FM QU",
        "FM %s",
        """Control the FM source (str strictly ``internal`` or ``external``, the
        rear MOD IN socket).""",
        validator=strict_discrete_set,
        values={"internal": "IM", "external": "XM"},
        map_values=True,
        cast=str,
        get_process=_flag("IM", "XM"),
    )

    fm_modulation_frequency: InstrumentProperty[int | None] = Instrument.control(
        "FM QU",
        "FM %s",
        """Control the internal oscillator frequency for FM in Hz (int strictly 400,
        1000 or 3000). Reads None with an external source.""",
        validator=strict_discrete_set,
        values=list(OSCILLATOR),
        set_process=lambda v: OSCILLATOR[v],
        cast=str,
        get_process=lambda v: {c: f for f, c in OSCILLATOR.items()}.get(
            _flag("F1", "F3", "F4")(v) or ""),
    )

    pm_source: InstrumentProperty[str | None] = Instrument.control(
        "PM QU",
        "PM %s",
        """Control the phase modulation source (str strictly ``internal`` or ``external``, the
        rear MOD IN socket).""",
        validator=strict_discrete_set,
        values={"internal": "IM", "external": "XM"},
        map_values=True,
        cast=str,
        get_process=_flag("IM", "XM"),
    )

    pm_modulation_frequency: InstrumentProperty[int | None] = Instrument.control(
        "PM QU",
        "PM %s",
        """Control the internal oscillator frequency for phase modulation in Hz (int strictly 400,
        1000 or 3000). Reads None with an external source.""",
        validator=strict_discrete_set,
        values=list(OSCILLATOR),
        set_process=lambda v: OSCILLATOR[v],
        cast=str,
        get_process=lambda v: {c: f for f, c in OSCILLATOR.items()}.get(
            _flag("F1", "F3", "F4")(v) or ""),
    )

    external_reference: InstrumentProperty[bool] = Instrument.control(
        "CF QU",
        "%s",
        """Control whether the frequency standard is external (bool), 1, 5 or 10 MHz.""",
        validator=strict_discrete_set,
        values={True: "XS", False: "IS"},
        map_values=True,
        cast=str,
        get_process=_flag("IS", "XS"),
    )

    @property
    def status(self) -> int:
        """Get the status byte (int) by a serial poll: bit 6 is set with a service
        request, bits 0 to 4 hold the error number."""
        return visa_resource(self.adapter).read_stb()

    def check_errors(self) -> list:
        """Read the status byte and log a new error.

        The error number stays in the status byte; it is new when the service request
        bit is set, which reading the status byte clears. The generator takes a few
        hundred ms to flag an error after the command.

        :return: List with [number, message], or empty.
        """
        status = self.status
        code = status & 0x1F
        if not status & 0x40 or code == 0:
            return []
        message = ERRORS.get(code, "unknown error")
        log.error(f"{self.name}: {code}, {message}")
        return [[code, message]]

    def reset(self) -> None:
        """Clear the instrument (selected device clear): 1 GHz, -127 dBm, no modulation,
        1 kHz internal modulation."""
        visa_resource(self.adapter).clear()

    def reset_reverse_power(self) -> None:
        """Reset the reverse power protection after it tripped."""
        self.write("RS")

    def store(self, register: int) -> None:
        """Store the settings: register 0 to 19 for all settings, 20 to 99 for the carrier
        frequency only."""
        strict_range(register, [0, 99])
        self.write(f"ST{register:02d}")

    def recall(self, register: int) -> None:
        """Recall register 0 to 99."""
        strict_range(register, [0, 99])
        self.write(f"RC{register:02d}")
