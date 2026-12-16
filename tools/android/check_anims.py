#!/usr/bin/env python3
"""story_anims.lookup: the resolver both the importer and the audit use (D-144).

A story row reads `anims.json[class]['anims'][anim][dir]`, and when the class populates a single qualifier table the row
draws that table's direction instead (D-141). The first version of that fallback used `tabs[0][dk]`, which raised KeyError
for a direction the single table does not have - and a KeyError there kills a whole data build (the user's st15). This
checks the four cases with a synthetic table, no game data needed:
  * a direct hit,
  * a single populated table at another index (the fallback),
  * a single populated table *without* the wanted direction -> None, not an exception,
  * a class with several tables (no guessing: only exact anims), and a class that is not in the file at all.

usage: check_anims.py   (make -C tools/android anims)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import story_anims


def main():
    e0 = {'frames': [1], 'max_speed': 5, 'loop': -1, 'back_to': 0}
    e1 = {'frames': [2], 'max_speed': 5, 'loop': -1, 'back_to': 0}
    e2 = {'frames': [3], 'max_speed': 5, 'loop': -1, 'back_to': 0}
    an = {
        'solo_1': {'anims': [None, None, {'0': e0}]},          # one populated table, at index 2 (sparkle5_284's shape)
        'solo_2': {'anims': [None, {'7': e1}]},                # one populated table with a direction nobody asks for
        'multi_3': {'anims': [{'0': e0}, {'0': e2}]},          # two tables: exact lookups only
        'none_4': {'anims': [None, None]},
    }
    cases = [
        ('direct', story_anims.lookup(an, 'multi_3', 0, 0), e0),
        ('second table', story_anims.lookup(an, 'multi_3', 1, 0), e2),
        ('one table, other anim', story_anims.lookup(an, 'solo_1', 0, 0), e0),
        ('one table, no such dir', story_anims.lookup(an, 'solo_1', 0, 16), None),
        ('one table, only a dir', story_anims.lookup(an, 'solo_2', 0, 0), None),
        ('two tables, anim missing', story_anims.lookup(an, 'multi_3', 5, 0), None),
        ('empty tables', story_anims.lookup(an, 'none_4', 0, 0), None),
        ('class not in the file', story_anims.lookup(an, 'ghost_9', 0, 0), None),
    ]
    bad = [(nm, got, want) for nm, got, want in cases if got is not want]
    for nm, got, want in bad:
        print('  FAILED story anims: %s: got %r, wanted %r' % (nm, got, want))
    if not bad:
        print('  story anims: direct, single-table and missing-direction rows resolve without raising')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
