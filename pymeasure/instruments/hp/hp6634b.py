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
from enum import IntFlag

from pymeasure.instruments import AdapterType, Instrument, SCPIMixin
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

BOOLS = {True: 1, False: 0}


class QuestionableStatus(IntFlag):
    """Questionable status condition register of the HP 6634B."""

    OVERVOLTAGE = 1
    OVERCURRENT = 2
    FUSE_BLOWN = 4
    OVERTEMPERATURE = 16
    REMOTE_INHIBIT = 512
    UNREGULATED = 1024
    MEASUREMENT_OVERLOAD = 16384  #: current exceeded the low measurement range


class OperationStatus(IntFlag):
    """Operation status condition register of the HP 6634B."""

    CALIBRATING = 1
    WAITING_FOR_TRIGGER = 32
    CONSTANT_VOLTAGE = 256
    CONSTANT_CURRENT = 1024
    NEGATIVE_CONSTANT_CURRENT = 2048


class HP6634B(SCPIMixin, Instrument):
    """Control the Hewlett Packard (Agilent) 6634B system DC power supply, 100 V / 1 A.

    The supply also sinks current. It measures its output voltage and current; the
    current has a 20 mA range for low currents (:attr:`current_range`). Protection
    trips (overvoltage, overcurrent with :attr:`current_protection_enabled`) latch until
    :meth:`clear_protection`.

    .. code-block:: python

        psu = HP6634B("GPIB::6")
        psu.reset()
        psu.voltage_setpoint = 4.2
        psu.current_limit = 0.5
        psu.output_enabled = True
        print(psu.voltage, psu.current)
    """

    def __init__(self, adapter: AdapterType, name: str = "Hewlett-Packard 6634B", **kwargs):
        super().__init__(adapter, name, **kwargs)

    complete: InstrumentProperty[str] = Instrument.measurement(
        "*OPC?",
        """Get "1" once all pending operations are complete (str). The supply replies
        "+1".""",
        cast=str,
        get_process=lambda v: str(int(v)),
    )

    voltage_setpoint: InstrumentProperty[float] = Instrument.control(
        "VOLT?",
        "VOLT %g",
        """Control the output voltage in V (float strictly from 0 to 102.38).""",
        validator=strict_range,
        values=[0, 102.38],
    )

    current_limit: InstrumentProperty[float] = Instrument.control(
        "CURR?",
        "CURR %g",
        """Control the output current limit in A (float strictly from 0 to 1.0238).""",
        validator=strict_range,
        values=[0, 1.0238],
    )

    output_enabled: InstrumentProperty[bool] = Instrument.control(
        "OUTP?",
        "OUTP %d",
        """Control whether the output is on (bool). Off is 0 V and a minimal current.""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    voltage: InstrumentProperty[float] = Instrument.measurement(
        "MEAS:VOLT?",
        """Measure the output voltage in V (float).""",
    )

    current: InstrumentProperty[float] = Instrument.measurement(
        "MEAS:CURR?",
        """Measure the output current in A (float); negative when sinking.""",
    )

    current_range: InstrumentProperty[float] = Instrument.control(
        "SENS:CURR:RANG?",
        "SENS:CURR:RANG %g",
        """Control the current measurement range by the largest current to measure, in A
        (float strictly from 0 to 1.0238). Up to 0.02 selects the 20 mA range; reading
        it returns the range's maximum.""",
        validator=strict_range,
        values=[0, 1.0238],
    )

    ovp_level: InstrumentProperty[float] = Instrument.control(
        "VOLT:PROT?",
        "VOLT:PROT %g",
        """Control the overvoltage protection level in V (float strictly from 0 to 110).""",
        validator=strict_range,
        values=[0, 110],
    )

    current_protection_enabled: InstrumentProperty[bool] = Instrument.control(
        "CURR:PROT:STAT?",
        "CURR:PROT:STAT %d",
        """Control whether reaching the current limit turns the output off (bool).""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    protection_delay: InstrumentProperty[float] = Instrument.control(
        "OUTP:PROT:DEL?",
        "OUTP:PROT:DEL %g",
        """Control the delay in s after a change before current protection can trip
        (float strictly from 0 to 2147483.647).""",
        validator=strict_range,
        values=[0, 2147483.647],
    )

    display_enabled: InstrumentProperty[bool] = Instrument.control(
        "DISP?",
        "DISP %d",
        """Control whether the front panel display is on (bool).""",
        validator=strict_discrete_set,
        values=BOOLS,
        map_values=True,
        cast=int,
    )

    questionable_status: InstrumentProperty[QuestionableStatus] = Instrument.measurement(
        "STAT:QUES:COND?",
        """Get the questionable status condition (:class:`QuestionableStatus`): the
        protection trips and conditions present now.""",
        cast=int,
        get_process=lambda v: QuestionableStatus(v),
    )

    operation_status: InstrumentProperty[OperationStatus] = Instrument.measurement(
        "STAT:OPER:COND?",
        """Get the operation status condition (:class:`OperationStatus`), for example
        constant voltage or constant current.""",
        cast=int,
        get_process=lambda v: OperationStatus(v),
    )

    def clear_protection(self) -> None:
        """Reset a latched protection trip; the output returns to its settings."""
        self.write("OUTP:PROT:CLE")
