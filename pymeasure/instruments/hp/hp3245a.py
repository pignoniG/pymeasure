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

from pymeasure.instruments import AdapterType, Channel, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


class Status(IntFlag):
    """Status register of the HP 3245A, as read by :attr:`HP3245A.status`."""

    DATA_AVAILABLE = 1
    USER_SERVICE_REQUEST = 4
    LOCAL = 8
    READY = 16  #: always clear in :attr:`HP3245A.status`: the query itself keeps it busy
    ERROR = 32
    SERVICE_REQUEST = 64


class HP3245AChannel(Channel):
    """An output channel of the HP 3245A universal source.

    Every command selects the channel with ``USE`` first, so the channels can be
    used in any order. Settings that the output can't produce (for example a voltage
    above the fixed range when autoranging is off) are refused by the instrument with
    an error, see :meth:`HP3245A.check_errors`.
    """

    FUNCTIONS = {
        "dc voltage": "DCV", "dc current": "DCI",
        "sine voltage": "ACV", "sine current": "ACI",
        "ramp voltage": "RPV", "ramp current": "RPI",
        "square voltage": "SQV", "square current": "SQI",
        "arbitrary voltage": "WFV", "arbitrary current": "WFI",
        "triggered dc voltage": "DCMEMV", "triggered dc current": "DCMEMI",
    }

    installed: InstrumentProperty[bool] = Channel.measurement(
        "CTYPE? {ch}",
        """Get whether this channel is installed (bool). Channel B is an option.""",
        cast=int,
        values={True: 21, False: 0},
        map_values=True,
    )

    function_: InstrumentProperty[str] = Channel.measurement(
        "USE {ch};APPLY?",
        """Get the output function (str in :attr:`FUNCTIONS`), as set by the last
        output setting such as :attr:`dc_voltage` or :attr:`sine_voltage`.""",
        cast=str,
        values=FUNCTIONS,
        map_values=True,
    )

    output_value: InstrumentProperty[float] = Channel.measurement(
        "USE {ch};OUTPUT?",
        """Get the programmed output value (float): in V or A for the DC functions,
        and the peak-to-peak amplitude for the waveforms.""",
    )

    dc_voltage: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY DCV %.8g",
        """Set a DC voltage output in V (float strictly from -10.25 to 10.25).

        With 50 Ohm output impedance (:attr:`impedance`) the limit is ±5.125 V into a
        50 Ohm load, and in low-resolution mode (:attr:`high_resolution_enabled`) it is
        ±10 V.""",
        validator=strict_range,
        values=[-10.25, 10.25],
    )

    dc_current: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY DCI %.8g",
        """Set a DC current output in A (float strictly from -0.1 to 0.1).""",
        validator=strict_range,
        values=[-0.1, 0.1],
    )

    sine_voltage: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY ACV %.8g",
        """Set a sine voltage output with this peak-to-peak amplitude in V
        (float strictly from 0.015625 to 20).

        The output impedance mode sets the limits: 0.03125 to 20 V with 0 Ohm, 0.015625
        to 10 V with 50 Ohm (:attr:`impedance`). Frequency and offset are set by
        :attr:`frequency` and :attr:`dc_offset`.""",
        validator=strict_range,
        values=[0.015625, 20],
    )

    sine_current: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY ACI %.8g",
        """Set a sine current output with this peak-to-peak amplitude in A
        (float strictly from 1e-5 to 0.2).""",
        validator=strict_range,
        values=[1e-5, 0.2],
    )

    ramp_voltage: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY RPV %.8g",
        """Set a ramp voltage output with this peak-to-peak amplitude in V
        (float strictly from 0.015625 to 20), with limits as for :attr:`sine_voltage`.

        The shape is set by :attr:`duty_cycle` (50 % is a triangle).""",
        validator=strict_range,
        values=[0.015625, 20],
    )

    ramp_current: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY RPI %.8g",
        """Set a ramp current output with this peak-to-peak amplitude in A
        (float strictly from 1e-5 to 0.2).""",
        validator=strict_range,
        values=[1e-5, 0.2],
    )

    square_voltage: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY SQV %.8g",
        """Set a square voltage output with this peak-to-peak amplitude in V
        (float strictly from 0.015625 to 20), with limits as for :attr:`sine_voltage`.""",
        validator=strict_range,
        values=[0.015625, 20],
    )

    square_current: InstrumentProperty[float] = Channel.setting(
        "USE {ch};APPLY SQI %.8g",
        """Set a square current output with this peak-to-peak amplitude in A
        (float strictly from 1e-5 to 0.2).""",
        validator=strict_range,
        values=[1e-5, 0.2],
    )

    output_range: InstrumentProperty[float] = Channel.control(
        "USE {ch};RANGE?",
        "USE {ch};RANGE %.8g",
        """Control the output range in V, A or V peak-to-peak (float strictly from 0 to 20).

        Setting it selects the smallest range of the present function that holds this
        value and turns autoranging off. Changing the function, :attr:`impedance` or
        :attr:`high_resolution_enabled` turns autoranging back on, so set the range
        after those.""",
        validator=strict_range,
        values=[0, 20],
    )

    autorange_enabled: InstrumentProperty[bool] = Channel.control(
        "USE {ch};ARANGE?",
        "USE {ch};ARANGE %s",
        """Control whether the output range follows the output value (bool).""",
        validator=strict_discrete_set,
        values={True: "ON", False: "OFF"},
        map_values=True,
        cast=str,
    )

    high_resolution_enabled: InstrumentProperty[bool] = Channel.control(
        "USE {ch};DCRES?",
        "USE {ch};DCRES %s",
        """Control whether DC outputs use high-resolution mode (bool).

        High resolution (the default) has 6 digits, two voltage ranges and 40 ms settling
        time. Low resolution has 3 digits, seven voltage ranges and 100 µs settling time.""",
        validator=strict_discrete_set,
        values={True: "HIGH", False: "LOW"},
        map_values=True,
        cast=str,
    )

    impedance: InstrumentProperty[int] = Channel.control(
        "USE {ch};IMP?",
        "USE {ch};IMP %d",
        """Control the output impedance for voltage outputs in Ohm (int strictly 0 or 50).

        With 50 Ohm the output reaches the programmed voltage only into a 50 Ohm load.""",
        validator=strict_discrete_set,
        values=[0, 50],
        cast=int,
    )

    terminal: InstrumentProperty[str] = Channel.control(
        "USE {ch};TERM?",
        "USE {ch};TERM %s",
        """Control which output terminals are connected (str strictly ``FRONT``,
        ``REAR`` or ``OFF``). ``OFF`` disconnects both.""",
        validator=strict_discrete_set,
        values={"FRONT": "FRONT", "REAR": "REAR", "OFF": "OPEN"},
        map_values=True,
        cast=str,
    )

    frequency: InstrumentProperty[float] = Channel.control(
        "USE {ch};FREQ?",
        "USE {ch};FREQ %.10g",
        """Control the waveform frequency in Hz (float strictly from 0 to 1e6).

        The resolution is 1 mHz. Ramps are specified up to 100 kHz.""",
        validator=strict_range,
        values=[0, 1e6],
        # FREQ? also returns the second frequency of the dual-frequency trigger mode
        get_process_list=lambda v: v[0],
    )

    duty_cycle: InstrumentProperty[float] = Channel.control(
        "USE {ch};DUTY?",
        "USE {ch};DUTY %.8g",
        """Control the duty cycle of ramp and square waves in % (float strictly from 5 to 95).

        Square waves above 100 kHz need 50 %.""",
        validator=strict_range,
        values=[5, 95],
    )

    dc_offset: InstrumentProperty[float] = Channel.control(
        "USE {ch};DCOFF?",
        "USE {ch};DCOFF %.8g",
        """Control the DC offset of waveforms in V, or in A for current waveforms
        (float strictly from -10 to 10).

        The peak of the waveform plus the offset must stay within half of the
        peak-to-peak range. The offset stays when the function changes, so set it to 0
        before switching between voltage and current waveforms.""",
        validator=strict_range,
        values=[-10, 10],
    )

    delay: InstrumentProperty[float] = Channel.control(
        "USE {ch};DELAY?",
        "USE {ch};DELAY %.3g",
        """Control the settling time after output changes in s (float strictly from
        0 to 9.99).

        The instrument waits this long before it executes the next command. It picks a
        default for each change (1 s when entering high-resolution DC, 40 ms after a
        high-resolution value change); a value set here stays until the next one.""",
        validator=strict_range,
        values=[0, 9.99],
    )

    def reset(self) -> None:
        """Reset this channel to its power-on state: 0 V DC on the front terminals."""
        self.write("RESET {ch}")


class HP3245A(Instrument):
    """Control the Hewlett Packard 3245A universal source.

    The 3245A has one output channel (:attr:`ch_a`) or, with option 001, two
    (:attr:`ch_b`). Each makes DC voltage and current, and sine, ramp and square
    waves of voltage or current.

    At power-on and after a ``RESET`` the 3245A doesn't assert EOI at the end of its
    replies, and it doesn't take commands while an output settles: a command sent then
    can be lost. :meth:`reset` turns on EOI (:attr:`eoi_enabled`) and the input buffer
    (:attr:`input_buffer_enabled`), which holds commands until the output has settled.

    .. code-block:: python

        source = HP3245A("GPIB::9")
        source.reset()
        source.ch_a.terminal = "REAR"
        source.ch_a.dc_voltage = 1.5
        source.check_errors()

        source.ch_a.frequency = 1000
        source.ch_a.sine_voltage = 2.828    # 1 V rms
    """

    ch_a = Instrument.ChannelCreator(HP3245AChannel, 0)
    ch_b = Instrument.ChannelCreator(HP3245AChannel, 100)

    def __init__(self, adapter: AdapterType, name: str = "Hewlett-Packard 3245A", **kwargs):
        # after an output change the instrument takes no commands for the settling
        # time, which can be up to 9.99 s (see HP3245AChannel.delay)
        kwargs.setdefault("timeout", 15000)
        super().__init__(adapter, name, **kwargs)

    id: InstrumentProperty[str] = Instrument.measurement(
        "ID?",
        """Get the model number (str), ``HP3245``.""",
        cast=str,
    )

    firmware_revision: InstrumentProperty[int] = Instrument.measurement(
        "REV?",
        """Get the firmware revision date code (int): year - 1960 and week, ``2843`` is
        week 43 of 1988.""",
        cast=int,
    )

    eoi_enabled: InstrumentProperty[bool] = Instrument.setting(
        "END %s",
        """Set whether the instrument asserts EOI with the last byte of a reply (bool).""",
        validator=strict_discrete_set,
        values={True: "ON", False: "OFF"},
        map_values=True,
    )

    input_buffer_enabled: InstrumentProperty[bool] = Instrument.setting(
        "INBUF %s",
        """Set whether commands are buffered while the instrument is busy (bool).

        Without it the instrument holds the bus while an output settles (up to the
        channel :attr:`~HP3245AChannel.delay`), and some interfaces lose the next
        command.""",
        validator=strict_discrete_set,
        values={True: "ON", False: "OFF"},
        map_values=True,
    )

    ready: InstrumentProperty[bool] = Instrument.measurement(
        "READY?",
        """Get whether the instrument has executed all commands it received (bool).

        It replies only once it is ready, so this waits for buffered commands.""",
        cast=int,
        values={True: 1, False: 0},
        map_values=True,
    )

    status: InstrumentProperty[Status] = Instrument.measurement(
        "STB?",
        """Get the status register (:class:`Status`).""",
        cast=int,
        get_process=lambda v: Status(v),
    )

    next_error: InstrumentProperty[list] = Instrument.measurement(
        "ERRSTR?",
        """Get the oldest error from the error register as [code, message] and remove it.
        Code 0 means no error. If you want to read and log all errors, use
        :meth:`check_errors` instead.""",
        cast=str,
        maxsplit=1,
        get_process_list=lambda v: [int(v[0]), v[1].strip().strip('"')],
    )

    def check_errors(self) -> list:
        """Read all errors from the instrument and log them.

        The instrument keeps up to four errors.

        :return: List of [code, message] entries.
        """
        errors = []
        while True:
            err = self.next_error
            if err[0] == 0:
                break
            log.error(f"{self.name}: {err[0]}, {err[1]}")
            errors.append(err)
        return errors

    def reset(self) -> None:
        """Reset the instrument, then turn on EOI and the input buffer.

        Both channels output 0 V DC on the front terminals. Arrays and subroutines in
        the instrument's memory are kept.
        """
        self.write("RESET;END ON;INBUF ON")

    def clear(self) -> None:
        """Clear the output buffer, the error register and the status register."""
        self.write("CLR")
