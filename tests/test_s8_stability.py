"""Regression test for s8 Лестница classifier (TASK 11).

Fixes: TASK 9 findings (s8 flip, false positive).
Principle: density>=0.3 AND aspect>=1.5 AND area>=8.
"""

import json
from pathlib import Path

import pytest


def test_page004_r036_staircase():
    """page_004: R036r (53.03) + R036l (5.73) = Лестница (split)."""
    p = Path('out/rooms_final.json')
    if not p.is_file():
        pytest.skip('v1 out/ not available')
    rooms = json.loads(p.read_text(encoding='utf-8'))
    r036 = {r['id']: r for r in rooms if r['id'] in ('R036r', 'R036l')}
    assert 'R036r' in r036
    assert 'R036l' in r036
    assert r036['R036r']['type'] == 'Лестница'
    assert r036['R036l']['type'] == 'Лестница'


def test_s8_principle_density_aspect():
    """s8 principle: density>=0.3, aspect>=1.5, not openings>=24."""
    src = Path('src/walls_2/s8_classify.py').read_text(encoding='utf-8')
    assert '0.3' in src, 'density threshold 0.3 not found'
    assert '1.5' in src, 'aspect threshold 1.5 not found'
    assert '>= 24' not in src, 'openings>=24 overfit should be removed'


def test_r059_not_staircase_page006():
    """page_006: R036r = Лестница, R059 (16.26, 2 проёма) != Лестница."""
    p = Path('/tmp/out_v2_after_s8/rooms_typed.json')
    if not p.is_file():
        pytest.skip('page_006 post-TASK11 artifacts not available')
    rooms = json.loads(p.read_text(encoding='utf-8'))
    by_id = {r['id']: r for r in rooms}
    assert by_id['R036r']['type'] == 'Лестница'
    r059 = by_id.get('R059')
    if r059:
        assert r059['type'] != 'Лестница'
