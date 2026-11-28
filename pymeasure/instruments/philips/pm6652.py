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
from typing import Any

from pymeasure.adapters.visa import visa_resource
from pymeasure.instruments import AdapterType, Channel, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

BOOL_MAP = {True: 1, False: 0}

#: status byte values that mean an error
ERROR_STATUS = {
    96: "limit alarm", 97: "error in test 1", 98: "error in test 2", 99: "error in test 3",
    100: "error in test 4", 110: "limit alarm, manual gating", 111: "programming error",
}

_SETTING = re.compile(r"(F|G)(\d+)|([A-Z]{2})([-+]?[\d.]+(?:E[-+]?\d+)?)")


def parse_reading(reply: str):
    """Value of a result string such as ``FA 0001.000000E+3``: a float, or [max, min] for
    the ``VM`` (Vmax, Vmin) and ``TL`` (trigger levels) results."""
    reply = reply.strip("\x00\r\n")
    code, body = reply[:2], reply[2:]
    if code in ("VM", "TL"):
        return [float(v) for v in body.split(",")]
    if body[:1] != " ":
        log.warning("PM 6652: counter overflow in %r", reply)
    text = body[1:].replace(" ", "")
    # a negative result has "-" in place of the last leading zero: 000-1234.56E+3
    if "-" in text.split("E")[0]:
        return -float(text.replace("-", "", 1))
    return float(text)


class PM6652Channel(Channel):
    """Input channel A or B of the PM 6652. Most of these settings switch input relays."""

    coupling: InstrumentProperty[str] = Channel.setting(
        "{ch}C%d",
        """Set the input coupling (str strictly ``AC`` or ``DC``).""",
        validator=strict_discrete_set,
        values={"DC": 0, "AC": 1},
        map_values=True,
    )

    slope: InstrumentProperty[str] = Channel.setting(
        "{ch}S%d",
        """Set the trigger slope (str strictly ``positive`` or ``negative``).""",
        validator=strict_discrete_set,
        values={"positive": 0, "negative": 1},
        map_values=True,
    )

    attenuation: InstrumentProperty[int] = Channel.setting(
        "{ch}A%d",
        """Set the input attenuator (int strictly 1 or 10).""",
        validator=strict_discrete_set,
        values={1: 0, 10: 1},
        map_values=True,
    )

    impedance: InstrumentProperty[float] = Channel.setting(
        "{ch}T%d",
        """Set the input impedance in Ohm (float strictly 1e6 or 50).""",
        validator=strict_discrete_set,
        values={1e6: 0, 50: 1},
        map_values=True,
    )

    trigger_level: InstrumentProperty[float] = Channel.setting(
        "{ch}L%.2f",
        """Set the trigger level in V (float strictly from -50 to 50).

        The range is ±5 V, or ±50 V with :attr:`attenuation` 10. It is used when
        :attr:`PM6652.trigger_level_mode` is ``manual``.""",
        validator=strict_range,
        values=[-50, 50],
    )


class PM6652(Instrument):
    """Control the Philips (Fluke) PM 6652 and PM 6654 programmable timer/counters.

    Settings are short codes that the counter can't report one by one; use
    :meth:`read_settings` for all of them. When addressed to talk the counter sends its
    latest result: :attr:`reading`. A wrong code is a programming error that stops the
    counter until the status byte is read, see :meth:`check_errors`.

    .. code-block:: python

        counter = PM6652("GPIB::10")
        counter.reset()
        counter.function_ = "frequency A"
        counter.measuring_time = 0.2
        print(counter.reading)          # Hz
    """

    FUNCTIONS = {
        "frequency A": "QB0F1", "frequency C": "QB0F2", "period A": "QB0F3",
        "ratio A/B": "QB0F4", "ratio C/B": "QB0F5", "time interval A-B": "QB0F6",
        "pulse width A": "QB0F7", "phase A-B": "QB0F8", "rise/fall time A": "QB0F9",
        "duty factor A": "QB0F10", "totalize A gated by B": "QB0F11",
        "totalize A start/stop by B": "QB0F12", "totalize A manual": "QB0F13",
        "vmax vmin A": "QB0F14", "vpp A": "QB0F15",
        "vmax vmin B": "F14QB1", "vpp B": "F15QB1",
    }

    def __init__(self, adapter: AdapterType, name: str = "Philips PM 6652", **kwargs):
        # a reading takes up to the measuring time (99 s) plus the time to synchronise
        kwargs.setdefault("timeout", 10000)
        super().__init__(adapter, name, **kwargs)

    ch_a = Instrument.ChannelCreator(PM6652Channel, "A")
    ch_b = Instrument.ChannelCreator(PM6652Channel, "B")

    function_: InstrumentProperty[str] = Instrument.setting(
        "%s",
        """Set the measurement function (str strictly in :attr:`FUNCTIONS`).

        The voltage functions measure Vmax and Vmin, or Vpp; on channel B they are only
        available from the bus. Frequency A uses the reciprocal method below 10 MHz.""",
        validator=strict_discrete_set,
        values=FUNCTIONS,
        map_values=True,
    )

    measuring_time: InstrumentProperty[float] = Instrument.setting(
        "SM%g",
        """Set the measuring time in s (float strictly from 1e-4 to 99).""",
        validator=strict_range,
        values=[1e-4, 99],
    )

    single_cycle_enabled: InstrumentProperty[bool] = Instrument.setting(
        "SS%d",
        """Set whether the counter measures a single cycle, with the shortest measuring
        time (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    triggered_mode_enabled: InstrumentProperty[bool] = Instrument.setting(
        "TE%d",
        """Set whether each measurement waits for :meth:`trigger` (bool); otherwise the
        counter measures continuously.""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    trigger_level_mode: InstrumentProperty[str] = Instrument.setting(
        "TL%d",
        """Set how the trigger levels are set (str strictly ``auto``, ``manual`` or
        ``potentiometer``). ``manual`` uses :attr:`PM6652Channel.trigger_level`.""",
        validator=strict_discrete_set,
        values={"potentiometer": 0, "manual": 1, "auto": 2},
        map_values=True,
    )

    common_input_enabled: InstrumentProperty[bool] = Instrument.setting(
        "CE%d",
        """Set whether input A feeds both channels (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    external_control: InstrumentProperty[str] = Instrument.setting(
        "G%d",
        """Set the external control of the measurement (str strictly ``off``, ``arming``,
        ``gate``, ``average``, ``arming inverted``, ``gate inverted`` or
        ``average inverted``).""",
        validator=strict_discrete_set,
        values={"off": 0, "arming": 1, "gate": 2, "average": 3, "arming inverted": 4,
                "gate inverted": 5, "average inverted": 6},
        map_values=True,
    )

    hold_off_enabled: InstrumentProperty[bool] = Instrument.setting(
        "HE%d",
        """Set whether the front panel hold-off is used (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    check_enabled: InstrumentProperty[bool] = Instrument.setting(
        "CH%d",
        """Set whether the counter measures its own reference (check mode) (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    math_enabled: InstrumentProperty[bool] = Instrument.setting(
        "ME%d",
        """Set whether results are scaled by :attr:`math_k` and :attr:`math_l` (bool):
        result = K × X + L.""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    math_k: InstrumentProperty[float] = Instrument.setting(
        "SK%g",
        """Set the math constant K, the scale factor (float).""",
    )

    math_l: InstrumentProperty[float] = Instrument.setting(
        "SL%g",
        """Set the math constant L, the offset (float).""",
    )

    srq_mode: InstrumentProperty[str] = Instrument.setting(
        "SQ%d",
        """Set when the counter requests service (str strictly ``off``, ``measurement``,
        ``outside limits`` or ``inside limits``). The limits come from the math
        constants with :attr:`math_enabled`.""",
        validator=strict_discrete_set,
        values={"off": 0, "measurement": 1, "outside limits": 2, "inside limits": 3},
        map_values=True,
    )

    eoi_enabled: InstrumentProperty[bool] = Instrument.setting(
        "MS%d",
        """Set whether the counter asserts EOI with the end of each result (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    leading_zeros_suppressed: InstrumentProperty[bool] = Instrument.setting(
        "LE%d",
        """Set whether leading zeros are left out of results (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    @property
    def reading(self):
        """Get the latest result (float): Hz, s, V, ratio, phase in degrees or count
        depending on the function, or [Vmax, Vmin] in V for ``vmax vmin``.

        It waits for the measurement in progress to finish."""
        return parse_reading(self.read())

    def _read_value(self, code: str) -> Any:
        self.write(f"{code}1")
        try:
            return parse_reading(self.read())
        finally:
            self.write(f"{code}0")

    @property
    def trigger_levels(self) -> list:
        """Get the trigger levels of channels A and B in V (list of float)."""
        return self._read_value("RL")

    @property
    def actual_measuring_time(self) -> float:
        """Get the measuring time in s (float), as set from the bus or front panel."""
        return self._read_value("RM")

    @property
    def hold_off_time(self) -> float:
        """Get the hold-off time in s (float), as set on the front panel."""
        return self._read_value("RH")

    def read_settings(self) -> dict:
        """Read all settings as {code: value}, for example ``{"F": 1, "SM": 0.2, ...}``.

        The codes are the programming codes, with the value that would be sent: ``F``
        function number, ``G`` external control, ``SM`` measuring time, ``AC`` coupling
        A, ``AL`` trigger level A, ``SK``/``SL`` math constants, and so on. The counter
        sends its 8 lines reliably only with EOI off, so EOI is turned off for this and
        on again afterwards (:attr:`eoi_enabled`).
        """
        self.write("MS0P0")
        lines: list = []
        try:
            # one reply through an interface that ends reads on a pause, or a line per read
            while len(lines) < 8:
                lines += [line for line in self.read().split("\n") if line.strip("\x00 \r")]
        finally:
            self.write("MS1")
        settings = {}
        for line in lines:
            for head, num, code, value in _SETTING.findall(line.strip("\x00 \r")):
                key, text = (head, num) if head else (code, value)
                settings[key] = float(text) if "." in text or "E" in text else int(text)
        settings["MS"] = 1
        return settings

    def trigger(self) -> None:
        """Start a new measurement, also in triggered mode."""
        self.write("X")

    def reset(self) -> None:
        """Set the default settings and turn on EOI.

        Frequency A, measuring time 0.1 s, automatic trigger levels, A: AC coupled,
        B: DC coupled, x1 attenuation, positive slope and 1 MOhm on both, free running.
        """
        self.write("D")
        self.write("MS1")

    @property
    def status(self) -> int:
        """Get the status byte (int) by a serial poll; it also releases the counter
        after a programming error.

        0, 8, 12, 64 and 72 mean ready, 16 to 28 busy, see the manual's status table,
        and :data:`ERROR_STATUS` the errors."""
        return visa_resource(self.adapter).read_stb()

    def check_errors(self) -> list:
        """Read the status byte and log an error it reports.

        :return: List with the error text, or empty.
        """
        status = self.status
        if status in ERROR_STATUS:
            log.error(f"{self.name}: {ERROR_STATUS[status]} (status {status})")
            return [ERROR_STATUS[status]]
        return []
