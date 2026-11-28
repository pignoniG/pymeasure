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

from pymeasure.instruments.marconi import Marconi2022D
from pymeasure.test import expected_protocol

# replies as the instrument sends them


def test_id():
    with expected_protocol(Marconi2022D, [("SF11 QU", "2022D 002 119164-028")]) as inst:
        assert inst.id == "2022D 002 119164-028"


@pytest.mark.parametrize("prop, query, reply, value", [
    ("frequency", "CF QU", "  CF 1000.000MZIS", 1e9),
    ("frequency", "CF QU", "  CF 123.4567MZXS", 123.4567e6),
    ("frequency", "CF QU", "  CF  10.00 KZIS", 10e3),
    ("external_reference", "CF QU", "  CF 1000.000MZIS", False),
    ("external_reference", "CF QU", "  CF 123.4567MZXS", True),
    ("level", "LV QU", "  LV-127.0DBC1", -127),
    ("level", "LV QU", "  LV  0.0DBC1", 0),
    ("level", "LV QU", "  LV 13.0DBC0", 13),
    ("rf_enabled", "LV QU", "  LV-127.0DBC1", True),
    ("rf_enabled", "LV QU", "  LV 13.0DBC0", False),
    ("am_depth", "AM QU", "  AM 50.0PCM1IM  F3", 50),
    ("am_enabled", "AM QU", "  AM 50.0PCM1IM  F3", True),
    ("am_enabled", "AM QU", "  AM  0.PCM0IM  F3", False),
    ("fm_deviation", "FM QU", "  FM 1.00KZM1IM  F3", 1e3),
    ("fm_enabled", "FM QU", "  FM  0.KZM0IM  F3", False),
    ("pm_deviation", "PM QU", "  PM 9.99RDM1XML1F3", 9.99),
    ("pm_enabled", "PM QU", "  PM 9.99RDM1XML1F3", True),
    ("am_source", "AM QU", "  AM  0.PCM0IM  F3", "internal"),
    ("am_source", "AM QU", "  AM  0.PCM0XML0", "external"),
    ("am_modulation_frequency", "AM QU", "  AM  0.PCM0IM  F1", 400),
    ("am_modulation_frequency", "AM QU", "  AM  0.PCM0XML0", None),
    ("fm_modulation_frequency", "FM QU", "  FM  0.KZM0IM  F4", 3000),
    ("pm_source", "PM QU", "  PM  0.RDM0IM  F4", "internal"),
])
def test_get(prop, query, reply, value):
    with expected_protocol(Marconi2022D, [(query, reply)]) as inst:
        assert getattr(inst, prop) == pytest.approx(value) if isinstance(value, float) \
            else getattr(inst, prop) == value


@pytest.mark.parametrize("prop, command, value", [
    ("frequency", "CF 10 MZ", 10e6),
    ("frequency", "CF 0.01 MZ", 10e3),
    ("frequency", "CF 1000 MZ", 1e9),
    ("frequency", "CF 123.4567 MZ", 123.4567e6),
    ("level", "LV -127.0 DB", -127),
    ("level", "LV 13.0 DB", 13),
    ("rf_enabled", "LV C0", False),
    ("am_depth", "AM 99.5 PC", 99.5),
    ("am_enabled", "AM M1", True),
    ("fm_deviation", "FM 999 KZ", 999e3),
    ("fm_deviation", "FM 1.5 KZ", 1.5e3),
    ("fm_enabled", "FM M0", False),
    ("pm_deviation", "PM 9.99 RD", 9.99),
    ("pm_enabled", "PM M1", True),
    ("am_source", "AM XM", "external"),
    ("fm_source", "FM IM", "internal"),
    ("am_modulation_frequency", "AM F1", 400),
    ("pm_modulation_frequency", "PM F4", 3000),
    ("external_reference", "XS", True),
])
def test_set(prop, command, value):
    with expected_protocol(Marconi2022D, [(command, None)]) as inst:
        setattr(inst, prop, value)


@pytest.mark.parametrize("prop, value", [
    ("frequency", 9e3), ("frequency", 1.1e9), ("level", -128), ("level", 14),
    ("am_depth", 100), ("fm_deviation", 1e6), ("pm_deviation", 10),
    ("am_modulation_frequency", 2000), ("fm_source", "both"),
])
def test_set_invalid(prop, value):
    with expected_protocol(Marconi2022D, []) as inst, pytest.raises(ValueError):
        setattr(inst, prop, value)


def test_store_recall():
    with expected_protocol(Marconi2022D, [("ST05", None), ("RC20", None), ("RS", None)]) as inst:
        inst.store(5)
        inst.recall(20)
        inst.reset_reverse_power()
    with expected_protocol(Marconi2022D, []) as inst, pytest.raises(ValueError):
        inst.store(100)


@pytest.mark.parametrize("status, errors", [
    (65, [[1, "request outside limits"]]),
    (81, [[17, "unrecognized GPIB mnemonic or character"]]),
    (17, []),            # error number left from before, no service request: not new
    (0, []),
])
def test_check_errors(status, errors):
    with expected_protocol(Marconi2022D, []) as inst:
        type(inst).status = status          # the serial poll can't go through the protocol
        try:
            assert inst.check_errors() == errors
        finally:
            del type(inst).status
