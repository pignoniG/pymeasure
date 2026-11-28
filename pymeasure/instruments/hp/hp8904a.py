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
from pymeasure.instruments import AdapterType, Channel, Instrument
from pymeasure.instruments.common_base import InstrumentProperty
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

ON_OFF = {True: "ON", False: "OF"}

#: help messages for the error numbers returned by :attr:`HP8904A.next_error`
ERRORS = {
    1: "a key was selected without specifying what the data was related to",
    2: "the key selected does not correspond to the function selected",
    3: "invalid HP-IB address entry",
    4: "the up or down key cannot be used with this function",
    8: "a front panel key is stuck",
    10: "the instrument cannot access the output board of OUTPUTS 1",
    11: "a hardware error was detected by the power-up checks",
    12: "the reference loop of the digital synthesis assembly is out of lock",
    13: "a reverse power error was detected on an output board",
    14: "the recalled save register does not contain a setting",
    15: "the selected function cannot be performed in the present mode",
    16: "the special function display can only be accessed from the main selection level",
    17: "invalid special function number",
    18: "special function number too large",
    19: "the number entered was too large for the function selected",
    20: "increment set is not available with the function selected",
    22: "an operation was directed to an output board which does not exist",
    24: "no set table modes or functions at this instrument level",
    31: "instrument is not configured for destination control",
    41: "numeric input error: exponent too large or improper number format",
    42: "numeric input error: number too large or too small, or negative when positive "
        "was required",
    43: "a number was sent when none was expected",
    44: "invalid waveform, modulation type, on/off or filter data",
    45: "waveform, modulation type, on/off or filter data received when none was expected",
    46: "invalid terminator (unit) for the present data type",
    47: "a terminator (unit) was received when none was expected",
    48: "a combination of errors 41 to 47",
    58: "command not permitted in this mode",
    59: "command not available in present window",
    101: "channel A cannot be used as a modulation source",
    102: "channel A has a dc waveform and cannot be modulated",
    103: "a channel with a dc waveform cannot be used as a modulation source",
    104: "an operation was directed to an output board which does not exist",
    105: "AM and DSB are mutually exclusive and one is already active",
    109: "the frequency is greater than the permitted maximum for this waveform",
    121: "the amplitude is greater than the permitted maximum",
    122: "the amplitude results in a sum greater than the maximum permitted value",
    123: "the frequency is greater than the maximum permitted value",
    150: "the selected waveform cannot be generated at the present frequency",
    151: "the dc waveform can only be selected for a channel routed to an output or off",
    152: "channel A waveform cannot be changed to dc while being modulated",
    153: "only one channel with a dc waveform can be summed into an output board",
    155: "the sync clock signal needed for phase synchronization is not present",
    160: "an operation was directed to an output board which does not exist",
}


class Status(IntFlag):
    """Status byte of the HP 8904A, as read by :attr:`HP8904A.status`."""

    INVALID_COMMAND = 1
    TIMEBASE_OUT_OF_LOCK = 2
    SEQUENCE_STARTED = 4
    SEQUENCE_STOPPED = 8
    REVERSE_POWER = 16
    SERVICE_REQUEST = 64


class HP8904AChannel(Channel):
    """A channel (A to D) of the HP 8904A.

    The channels can only be set and read in channel configuration mode, see
    :attr:`HP8904A.mode`; elsewhere a query replies "? No Data ?" and sets error 15.
    Channels B to D need option 001.
    """

    SHAPES = {"sine": "SI", "ramp": "RA", "triangle": "TR", "square": "SQ", "noise": "NS",
              "dc": "DC"}
    SHAPE_CODES = {1: "sine", 2: "ramp", 3: "triangle", 4: "dc", 5: "noise", 6: "square"}
    DESTINATIONS = {"output 1": "OC1", "output 2": "OC2", "off": "OF", "am": "AM", "fm": "FM",
                    "pm": "PM", "dsb": "DS", "pulse": "PU"}
    DESTINATION_CODES = {7: "am", 8: "fm", 9: "pm", 10: "dsb", 11: "pulse", 12: "output 1",
                         13: "output 2", 16: "off"}

    frequency: InstrumentProperty[float] = Channel.control(
        "FR{ch}?",
        "FR{ch}%.1fHZ",
        """Control the frequency in Hz (float strictly from 0 to 600e3).

        Sine goes to 600 kHz; square, triangle and ramp to 50 kHz. The resolution is
        0.1 Hz.""",
        validator=strict_range,
        values=[0, 600e3],
    )

    amplitude: InstrumentProperty[float] = Channel.control(
        "AP{ch}?",
        "AP{ch}%.6fVL",
        """Control the amplitude in V (float strictly from -10 to 10), for a channel
        routed to an output or used for DSB modulation.

        The amplitude is the peak-to-peak voltage into a 50 Ohm load, which is the same
        as the peak voltage with no load: 1 V reads 2 Vpp on a high impedance input.
        A negative value is only valid for the ``dc`` shape. For a channel used as AM,
        FM or phase modulation source, reading it returns the depth in %, the deviation
        in Hz or the deviation in degrees.""",
        validator=strict_range,
        values=[-10, 10],
    )

    shape: InstrumentProperty[str | None] = Channel.control(
        "WF{ch}?",
        "WF{ch}%s",
        """Control the waveform (str strictly in :attr:`SHAPES`).""",
        validator=strict_discrete_set,
        values=list(SHAPES),
        set_process=lambda v: HP8904AChannel.SHAPES[v],
        get_process=lambda v: HP8904AChannel.SHAPE_CODES.get(int(v)),
    )

    phase: InstrumentProperty[float] = Channel.control(
        "PH{ch}?",
        "PH{ch}%.1fDG",
        """Control the phase in degrees (float strictly from 0 to 359.9).

        Use :meth:`HP8904A.reset_phase` for a common zero phase reference.""",
        validator=strict_range,
        values=[0, 359.9],
    )

    destination: InstrumentProperty[str | None] = Channel.control(
        "DE{ch}?",
        "DE{ch}%s",
        """Control where the channel goes (str strictly in :attr:`DESTINATIONS`): an
        output (``output 2`` needs option 002), ``off``, or a modulation of channel A
        (option 001; channel A itself can't be a modulation source).""",
        validator=strict_discrete_set,
        values=list(DESTINATIONS),
        set_process=lambda v: HP8904AChannel.DESTINATIONS[v],
        get_process=lambda v: HP8904AChannel.DESTINATION_CODES.get(int(v)),
    )


class HP8904A(Instrument):
    """Control the Hewlett Packard 8904A multifunction synthesizer.

    Up to four channels A to D (:attr:`ch_a` ...; B to D need option 001) make sine,
    ramp, triangle, square, noise or dc signals. They are summed into output 1 or 2
    (option 002) or modulate channel A. Invalid commands are reported by the error
    number, see :meth:`check_errors`.

    .. code-block:: python

        synth = HP8904A("GPIB::26")
        synth.reset()                   # preset, then channel configuration mode
        synth.ch_a.shape = "sine"
        synth.ch_a.frequency = 1000
        synth.ch_a.amplitude = 1        # 1 Vpp into 50 Ohm, 2 Vpp unloaded
        synth.output_1_enabled = True
        synth.check_errors()
    """

    ch_a = Instrument.ChannelCreator(HP8904AChannel, "A")
    ch_b = Instrument.ChannelCreator(HP8904AChannel, "B")
    ch_c = Instrument.ChannelCreator(HP8904AChannel, "C")
    ch_d = Instrument.ChannelCreator(HP8904AChannel, "D")

    def __init__(self, adapter: AdapterType, name: str = "Hewlett-Packard 8904A", **kwargs):
        super().__init__(adapter, name, **kwargs)

    id: InstrumentProperty[str] = Instrument.measurement(
        "ID",
        """Get the identification (str): model, options, firmware revision and serial
        number.""",
        cast=str,
        get_process=lambda v: " ".join(v.split()),
    )

    next_error: InstrumentProperty[int] = Instrument.measurement(
        "HP",
        """Get the number of the latest error (int), 0 for none; see :data:`ERRORS`.""",
        cast=int,
    )

    mode: InstrumentProperty[str] = Instrument.setting(
        "GM%d",
        """Set the operating mode (str strictly ``channel configuration``, ``tone
        sequence``, ``dtmf sequence`` or ``digital sequence``; the sequences need
        option 001).

        Entering channel configuration mode resets all channels to their defaults, also
        when the instrument is already in it: set it once, then the channels.""",
        validator=strict_discrete_set,
        values={"channel configuration": 0, "tone sequence": 2, "dtmf sequence": 3,
                "digital sequence": 4},
        map_values=True,
    )

    output_1_enabled: InstrumentProperty[bool] = Instrument.setting(
        "OO1%s",
        """Set whether output 1 is on (bool).""",
        validator=strict_discrete_set,
        values=ON_OFF,
        map_values=True,
    )

    output_2_enabled: InstrumentProperty[bool] = Instrument.setting(
        "OO2%s",
        """Set whether output 2 is on (bool), with option 002.""",
        validator=strict_discrete_set,
        values=ON_OFF,
        map_values=True,
    )

    output_1_floating: InstrumentProperty[bool] = Instrument.setting(
        "FC1%s",
        """Set whether output 1 floats from ground (bool).""",
        validator=strict_discrete_set,
        values=ON_OFF,
        map_values=True,
    )

    output_2_floating: InstrumentProperty[bool] = Instrument.setting(
        "FC2%s",
        """Set whether output 2 floats from ground (bool), with option 002.""",
        validator=strict_discrete_set,
        values=ON_OFF,
        map_values=True,
    )

    output_1_filter: InstrumentProperty[str] = Instrument.setting(
        "FS1%s",
        """Set the filter of output 1 (str strictly ``auto``, ``elliptic`` (sharp cutoff)
        or ``gaussian`` (low overshoot)).""",
        validator=strict_discrete_set,
        values={"auto": "AU", "elliptic": "SH", "gaussian": "LO"},
        map_values=True,
    )

    output_2_filter: InstrumentProperty[str] = Instrument.setting(
        "FS2%s",
        """Set the filter of output 2 (str strictly ``auto``, ``elliptic`` or
        ``gaussian``), with option 002.""",
        validator=strict_discrete_set,
        values={"auto": "AU", "elliptic": "SH", "gaussian": "LO"},
        map_values=True,
    )

    external_reference: InstrumentProperty[bool] = Instrument.measurement(
        "EO",
        """Get whether the time base uses an external reference (bool).""",
        cast=int,
        values={True: 1, False: 0},
        map_values=True,
    )

    srq_mask: InstrumentProperty[int] = Instrument.control(
        "RM",
        "SM%d",
        """Control which :class:`Status` bits request service (int strictly from 0 to
        255).""",
        validator=strict_range,
        values=[0, 255],
        cast=int,
    )

    special_functions: InstrumentProperty[int] = Instrument.control(
        "RSF",
        "SF%d",
        """Control the special function flags (int strictly from 0 to 65535): 1 recall
        last state at power-up, 2 no automatic phase reset, 4 no beeper, 8 reverse
        modulating waveforms, 16 no output blanking, 32 floating outputs at power-up.

        They can only be set at the main selection level, see :meth:`exit_mode`.""",
        validator=strict_range,
        values=[0, 65535],
        cast=int,
    )

    @property
    def status(self) -> Status:
        """Get the status byte (:class:`Status`) by a serial poll. This clears it."""
        return Status(visa_resource(self.adapter).read_stb() & 0x7F)

    def check_errors(self) -> list:
        """Read the latest error and log it.

        :return: List with [number, message], or empty.
        """
        code = self.next_error
        if code == 0:
            return []
        message = ERRORS.get(code, "unknown error")
        log.error(f"{self.name}: {code}, {message}")
        return [[code, message]]

    def reset(self) -> None:
        """Preset the instrument and enter channel configuration mode."""
        self.write("PS")
        self.write("GM0")

    def exit_mode(self) -> None:
        """Return to the main selection level."""
        self.write("EM")

    def reset_phase(self) -> None:
        """Set a common zero phase reference for the channels."""
        self.write("PR")

    def reset_reverse_power(self) -> None:
        """Reset the reverse power protection after it tripped."""
        self.write("RP")

    def save(self, register: int) -> None:
        """Save the setting in register 0 to 11."""
        strict_range(register, [0, 11])
        self.write(f"SV{register:d}")

    def recall(self, register: int) -> None:
        """Recall the setting from register 0 to 11."""
        strict_range(register, [0, 11])
        self.write(f"RC{register:d}")
