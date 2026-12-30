"""Verify that every shipped UI font weight covers Vietnamese, including combining marks."""
from pathlib import Path
import struct

import pytest

ROOT = Path(__file__).resolve().parents[3]
FONTS = ROOT / 'apps/web/static/fonts'
CODEPOINTS = [*range(0x1EA0, 0x1EFA), 0x102, 0x103, 0x110, 0x111, 0x1A0, 0x1A1, 0x1AF, 0x1B0, 0xC2, 0xE2, 0xCA, 0xEA, 0xD4, 0xF4, 0x300, 0x301, 0x302, 0x303, 0x306, 0x309, 0x31B, 0x323]


def tables(data):
    count = struct.unpack_from('>H', data, 4)[0]
    return {data[12 + i * 16:16 + i * 16].decode('ascii'): struct.unpack_from('>II', data, 20 + i * 16) for i in range(count)}


def glyph(data, base, codepoint):
    kind = struct.unpack_from('>H', data, base)[0]
    if kind == 12:
        for i in range(struct.unpack_from('>I', data, base + 12)[0]):
            start, end, first = struct.unpack_from('>III', data, base + 16 + 12 * i)
            if start <= codepoint <= end:
                return first + codepoint - start
    if kind == 4 and codepoint <= 0xFFFF:
        count = struct.unpack_from('>H', data, base + 6)[0] // 2
        ends = base + 14
        starts = ends + count * 2 + 2
        deltas = starts + count * 2
        offsets = deltas + count * 2
        for i in range(count):
            start = struct.unpack_from('>H', data, starts + i * 2)[0]
            end = struct.unpack_from('>H', data, ends + i * 2)[0]
            if start <= codepoint <= end:
                delta = struct.unpack_from('>h', data, deltas + i * 2)[0]
                offset = struct.unpack_from('>H', data, offsets + i * 2)[0]
                if not offset:
                    return (codepoint + delta) & 0xFFFF
                value = struct.unpack_from('>H', data, offsets + i * 2 + offset + (codepoint - start) * 2)[0]
                return (value + delta) & 0xFFFF if value else 0
    return 0


@pytest.mark.parametrize('name,weight', [('Regular', 400), ('Medium', 500), ('SemiBold', 600), ('Bold', 700)])
def test_local_font_covers_vietnamese(name, weight):
    data = (FONTS / f'BeVietnamPro-{name}.ttf').read_bytes()
    info = tables(data)
    assert struct.unpack_from('>H', data, info['OS/2'][0] + 4)[0] == weight
    base = info['cmap'][0]
    subtables = [base + struct.unpack_from('>I', data, base + 8 + i * 8)[0] for i in range(struct.unpack_from('>H', data, base + 2)[0])]
    missing = [f'U+{codepoint:04X}' for codepoint in CODEPOINTS if not any(glyph(data, table, codepoint) for table in subtables)]
    assert not missing, f'{name}: {missing}'


def test_styles_do_not_reference_unavailable_ui_font():
    for path in (ROOT / 'apps/web/static/css').glob('*.css'):
        assert 'Bricolage Grotesque' not in path.read_text(encoding='utf-8'), path.name


def test_rounded_variable_font_covers_vietnamese_and_heading_weights():
    data = (FONTS / 'Nunito-Variable.ttf').read_bytes()
    info = tables(data)
    base = info['cmap'][0]
    subtables = [base + struct.unpack_from('>I', data, base + 8 + i * 8)[0] for i in range(struct.unpack_from('>H', data, base + 2)[0])]
    assert all(any(glyph(data, table, point) for table in subtables) for point in CODEPOINTS)
    base = info['fvar'][0]
    first, _, count, size = struct.unpack_from('>HHHH', data, base + 4)
    axes = {data[base + first + i * size:base + first + i * size + 4].decode('ascii'): struct.unpack_from('>iii', data, base + first + i * size + 4) for i in range(count)}
    minimum, _, maximum = axes['wght']
    assert minimum / 65536 <= 400 and maximum / 65536 >= 800
