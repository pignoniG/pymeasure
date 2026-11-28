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

from pymeasure.adapters.visa import visa_resource
from pymeasure.instruments import AdapterType, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

BOOL_MAP = {True: 1, False: 0}


class Status(IntFlag):
    """Status byte of the HP 3456A, as read by a serial poll.

    A condition sets its bit only if it is enabled in :attr:`HP3456A.srq_mask`.
    """

    FRONT_PANEL_SRQ = 1
    PROGRAM_MEMORY_COMPLETE = 2
    DATA_READY = 4
    TRIGGER_TOO_FAST = 8
    ERROR = 16  #: illegal instrument state, internal error or syntax error
    PROGRAM_MEMORY_ERROR = 32
    SERVICE_REQUEST = 64
    LIMITS_FAILURE = 128


class HP3456A(Instrument):
    """Control the Hewlett Packard 3456A 6 1/2 digit voltmeter.

    The 3456A predates SCPI: it is programmed with short codes and cannot report
    its configuration, so the configuration properties are set-only. Its numeric
    registers (integration time, number of readings, delay, math constants and
    statistics) can be read back. The meter takes commands only while the bus
    asserts REN (remote enable).

    Readings are in V, or in Ohm for the resistance functions. An overload reads
    as ±1.999999e15. Instruments with the 7½-digit ROM add a 7th digit in
    7½-digit mode (:attr:`display_digits` = 7) and use :attr:`math_function`
    ``RTD_F``/``RTD_C`` instead of the thermistor functions.

    .. code-block:: python

        dmm = HP3456A("GPIB::22")
        dmm.reset()
        dmm.function_ = "DCV"
        dmm.voltage_range = 10
        dmm.nplc = 10
        dmm.trigger_mode = "hold"
        print(dmm.reading)          # one triggered reading in V

        dmm.sample_count = 5
        print(dmm.reading)          # list of 5 readings
    """

    FUNCTIONS = {
        "DCV": "S0F1", "ACV": "S0F2", "ACDCV": "S0F3", "R2W": "S0F4", "R4W": "S0F5",
        "DCV_RATIO": "S1F1", "ACV_RATIO": "S1F2", "ACDCV_RATIO": "S1F3",
        "R2W_OC": "S1F4", "R4W_OC": "S1F5",
    }
    MATH_FUNCTIONS = {
        "OFF": 0, "PASS_FAIL": 1, "STATISTICS": 2, "NULL": 3, "DBM": 4,
        "THERMISTOR_F": 5, "THERMISTOR_C": 6, "SCALE": 7, "PERCENT_ERROR": 8, "DB": 9,
        # the same codes on the 7½-digit ROM, which converts RTDs instead of thermistors
        "RTD_F": 5, "RTD_C": 6,
    }

    def __init__(self, adapter: AdapterType, name: str = "Hewlett-Packard 3456A", **kwargs):
        # a reading at 100 power line cycles with autozero takes several seconds
        kwargs.setdefault("timeout", 10000)
        super().__init__(adapter, name, **kwargs)

    function_: InstrumentProperty[str] = Instrument.setting(
        "%s",
        """Set the measurement function (str strictly in :attr:`FUNCTIONS`).

        ``DCV``, ``ACV``, ``ACDCV`` (AC+DC voltage), ``R2W`` and ``R4W`` (2- and 4-wire
        resistance), the ratio functions ``DCV_RATIO``, ``ACV_RATIO`` and ``ACDCV_RATIO``
        (measured voltage divided by the DC reference voltage), and offset compensated
        resistance ``R2W_OC`` and ``R4W_OC``.""",
        validator=strict_discrete_set,
        values=FUNCTIONS,
        map_values=True,
    )

    voltage_range: InstrumentProperty[float] = Instrument.setting(
        "R%d",
        """Set a fixed voltage range in V (float strictly in 0.1, 1, 10, 100, 1000).

        This turns autoranging off, see :meth:`autorange`. ACV and ACDCV have no 0.1 V
        range: the meter flags an error and stops measuring until the next valid command.""",
        validator=strict_discrete_set,
        values={0.1: 2, 1: 3, 10: 4, 100: 5, 1000: 6},
        map_values=True,
    )

    resistance_range: InstrumentProperty[float] = Instrument.setting(
        "R%d",
        """Set a fixed resistance range in Ohm (float strictly in 100, 1e3, ... 1e9).

        This turns autoranging off, see :meth:`autorange`.""",
        validator=strict_discrete_set,
        values={100: 2, 1e3: 3, 1e4: 4, 1e5: 5, 1e6: 6, 1e7: 7, 1e8: 8, 1e9: 9},
        map_values=True,
    )

    trigger_mode: InstrumentProperty[str] = Instrument.setting(
        "T%d",
        """Set how measurements are triggered (str strictly in 'internal', 'external', 'hold').

        ``internal`` measures continuously, ``external`` on the rear panel trigger input
        and ``hold`` only when triggered by :attr:`reading` or :meth:`trigger`.""",
        validator=strict_discrete_set,
        values={"internal": 1, "external": 2, "hold": 4},
        map_values=True,
    )

    reading = Instrument.measurement(
        "T3",
        """Measure by triggering once and get the reading (float, or list of floats if
        :attr:`sample_count` is larger than 1).

        Use it with :attr:`trigger_mode` ``hold``; in ``internal`` mode the instrument
        measures continuously anyway.""",
    )

    autozero_enabled: InstrumentProperty[bool] = Instrument.setting(
        "Z%d",
        """Set whether autozero is enabled (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    filter_enabled: InstrumentProperty[bool] = Instrument.setting(
        "FL%d",
        """Set whether the analog input filter is enabled (bool).""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    display_enabled: InstrumentProperty[bool] = Instrument.setting(
        "D%d",
        """Set whether the display is enabled (bool). Turning it off speeds up measuring.""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    reading_storage_enabled: InstrumentProperty[bool] = Instrument.setting(
        "RS%d",
        """Set whether readings are stored in the internal memory (bool).

        Stored readings are recalled with :attr:`r_register` and :attr:`reading`.""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    system_output_enabled: InstrumentProperty[bool] = Instrument.setting(
        "SO%d",
        """Set whether the system output mode is enabled (bool).

        In this mode a new measurement only starts after the previous reading has been
        read, so a slow controller does not miss readings.""",
        validator=strict_discrete_set,
        values=BOOL_MAP,
        map_values=True,
    )

    math_function: InstrumentProperty[str] = Instrument.setting(
        "M%d",
        """Set the math function (str strictly in :attr:`MATH_FUNCTIONS`).

        ``PASS_FAIL`` compares with :attr:`lower_register` and :attr:`upper_register`,
        ``STATISTICS`` fills the statistics registers, ``NULL`` subtracts the first reading,
        ``DBM`` uses :attr:`r_register` as reference resistance, ``THERMISTOR_F`` and
        ``THERMISTOR_C`` convert a 5 kOhm thermistor resistance, ``SCALE`` is (X-Z)/Y,
        ``PERCENT_ERROR`` is 100 (X-Y)/Y and ``DB`` is 20 log(X/Y).

        On the 7½-digit ROM, codes 5 and 6 (``RTD_F``, ``RTD_C``) convert a platinum RTD
        measured in 4-wire ohms (IEC 60751) to °F or °C, with :attr:`z_register` as R0
        (0 means 100 Ohm).""",
        validator=strict_discrete_set,
        values=MATH_FUNCTIONS,
        map_values=True,
    )

    nplc: InstrumentProperty[float] = Instrument.control(
        "REI", "%gSTI",
        """Control the integration time in power line cycles (float strictly in 0.01, 0.1,
        1, 10, 100).""",
        validator=strict_discrete_set,
        values=[0.01, 0.1, 1, 10, 100],
    )

    sample_count: InstrumentProperty[int] = Instrument.control(
        "REN", "%dSTN",
        """Control the number of readings per trigger (int strictly from 1 to 9999).""",
        validator=strict_range,
        values=[1, 9999],
        get_process=round,
    )

    display_digits: InstrumentProperty[int] = Instrument.control(
        "REG", "%dSTG",
        """Control the number of digits displayed (int strictly from 3 to 7).

        The integration time limits the number of digits, see :attr:`nplc`. 7 needs the
        7½-digit ROM: it turns on 7½-digit mode (readings over the bus get a 7th digit,
        real at 10 and 100 PLC) and reads back as 6.""",
        validator=strict_range,
        values=[3, 7],
        get_process=round,
    )

    trigger_delay: InstrumentProperty[float] = Instrument.control(
        "RED", "%gSTD",
        """Control the settling delay before each measurement in s (float strictly from -1
        to 999.999).

        A negative value restores the automatic delay chosen for the function and range.""",
        validator=strict_range,
        values=[-1, 999.999],
    )

    # Getting a register makes the meter send its value and stop measuring until the
    # next command, like the front panel recall.
    lower_register: InstrumentProperty[float] = Instrument.control(
        "REL", "%gSTL",
        """Control the lower register (float).

        It holds the lower limit for ``PASS_FAIL`` and the lowest reading in
        ``STATISTICS``.""",
    )

    upper_register: InstrumentProperty[float] = Instrument.control(
        "REU", "%gSTU",
        """Control the upper register (float).

        It holds the upper limit for ``PASS_FAIL`` and the highest reading in
        ``STATISTICS``.""",
    )

    y_register: InstrumentProperty[float] = Instrument.control(
        "REY", "%gSTY",
        """Control the Y register (float), the divisor of the ``SCALE``,
        ``PERCENT_ERROR`` and ``DB`` math functions.""",
    )

    z_register: InstrumentProperty[float] = Instrument.control(
        "REZ", "%gSTZ",
        """Control the Z register (float), the offset of the ``SCALE`` math function.

        On the 7½-digit ROM it is also R0 of the ``RTD_F`` and ``RTD_C`` functions.""",
    )

    r_register: InstrumentProperty[float] = Instrument.control(
        "RER", "%gSTR",
        """Control the R register (float).

        It holds the reference resistance of the ``DBM`` math function. With reading storage,
        storing n here and then getting it recalls stored reading number n; a negative n
        recalls the readings from number -n on.""",
    )

    statistics_mean: InstrumentProperty[float] = Instrument.measurement(
        "REM",
        """Get the mean of the readings taken with the ``STATISTICS`` math function (float).""",
    )

    statistics_variance: InstrumentProperty[float] = Instrument.measurement(
        "REV",
        """Get the variance of the readings taken with the ``STATISTICS`` math function
        (float).""",
    )

    statistics_count: InstrumentProperty[int] = Instrument.measurement(
        "REC",
        """Get the number of readings taken with the ``STATISTICS`` math function (int).""",
        get_process=round,
    )

    srq_mask: InstrumentProperty[int] = Instrument.setting(
        "SM%03o",
        """Set which conditions request service (:class:`Status` flags, int strictly from
        0 to 255).""",
        validator=strict_range,
        values=[0, 255],
        set_process=int,
    )

    terminals_used: InstrumentProperty[str] = Instrument.measurement(
        "SW1",
        """Get the selected input terminals (str, 'FRONT' or 'REAR').""",
        values={"FRONT": 1, "REAR": 0},
        map_values=True,
        cast=int,
    )

    @property
    def status(self) -> Status:
        """Get the status byte by a serial poll (:class:`Status`)."""
        return Status(visa_resource(self.adapter).read_stb())

    def autorange(self) -> None:
        """Select autoranging, in the function that is set."""
        self.write("R1")

    def trigger(self) -> None:
        """Trigger a measurement without reading it."""
        self.write("T3")

    def reset(self) -> None:
        """Reset the instrument to its turn-on state (the 'home' command)."""
        self.write("H")

    def clear(self) -> None:
        """Clear the instrument with a device clear (same state as :meth:`reset`)."""
        visa_resource(self.adapter).clear()

    def check_errors(self) -> list:
        """Read the status byte and log an error if the error bit is set.

        The bit is only set if :attr:`srq_mask` includes ``Status.ERROR``.

        :return: List with the status if it shows an error, otherwise empty.
        """
        status = self.status
        if status & Status.ERROR:
            log.error("%s: illegal instrument state, internal error or syntax error", self.name)
            return [status]
        return []
