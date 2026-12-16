"""The one place that resolves a story row's animation table (D-141, D-144).

`tables/frames/anims.json` keeps one entry per class: `anims[anim][dir]` -> {frames, max_speed, loop, back_to}, with five
"qualifier" tables per class of which usually one is populated. A row of `tables/story/rows.json` names (class, anim, dir);
this module answers "which table entry does that row draw", and both the importer (`import_frame.story_rows`) and the audit
(`tools/android/check_story_scripts.py`) ask it - the audit used to re-implement the lookup, and a difference between the two
(the audit used `.get`, the importer `[...]`) let a missing direction raise KeyError inside a data build (st15). One function,
one answer.
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def single_table(an, cls, dk):
    """A class whose animation table has exactly one populated entry (sparkle5_284, effectsdust01_369: every direction lives at
    index 4, the others are empty) can only draw from that entry - the script's anim index is not the table's, but there is
    nothing else it could mean. Returns that entry's direction `dk`, or None when the class has several tables or not that
    direction (those really are not in the data)."""
    try:
        tabs = [t for t in an[cls]['anims'] if t]
    except (KeyError, TypeError):
        return None
    return tabs[0].get(str(dk)) if len(tabs) == 1 else None


def lookup(an, cls, anim, dk):
    """the entry a story row (cls, anim, dir) draws: `anims[anim][dir]`, else the single populated table's direction (D-141);
    None when the data has neither."""
    try:
        d = an[cls]['anims'][anim][str(dk)]
        if d:
            return d
    except (KeyError, IndexError, TypeError):
        pass
    return single_table(an, cls, dk)


def load(path=None):
    return json.load(open(path or os.path.join(ROOT, 'tables', 'frames', 'anims.json'), encoding='utf-8'))
