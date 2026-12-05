"""Listen's Blind test (ui\\listen.py, 2026-12-04: it was the tick box Hide the names). Blind test shows the
versions as A, B, C… in a random sequence, the first one playing, and keys 1-9 choose by letter; This one sounds best
shows the names ("A = name") and the line "You picked X = name"; Try again hides and mixes them again, and from the
second round the line counts how often each version was the pick; Stop gives the names and their own sequence back.
Only the buttons of the test's state show. With one version, nothing starts. A version removed or added during a
test keeps a valid sequence. Blind test hidden in Settings › Features ends a test that runs. The Guide's demo of
"Compare by ear" leaves the card as it was.
One Make an EQ for the file (the eq_screen fixture), with a result and two EQs to compare. Nothing is played
(tests\\listen\\conftest.py stands in for the sound card)."""
import types

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QPushButton

from helpers import eqpage, qt

COVERS = ("ui.listen", "ui.features", "ui.guide_eq")

PIN_FILTERS = ([{"type": "PK", "freq": 1500, "gain": 2.5, "q": 1}],
               [{"type": "PK", "freq": 2500, "gain": -2, "q": 1.5}])


@pytest.fixture(scope="module")
def card(eq_screen):
    """Make an EQ with a result and two EQs to compare (4 versions); the card's list as it was after the file."""
    s = eq_screen
    eqpage.quick_run(s)
    lis = s.page.listen
    was = list(lis.pins)
    for n, filters in enumerate(PIN_FILTERS):
        lis.add(f"Blind check {n + 1}", filters)
    lis.choose("sel")
    yield types.SimpleNamespace(s=s, page=s.page, lis=lis)
    lis.blind_end()
    lis.pins = was
    lis.save_pins()


@pytest.fixture(autouse=True)
def no_test_after(card):
    yield
    card.lis.blind_end()
    qt.pump(30)


def _texts(lis):
    """The words of the versions' buttons, in their sequence on the card."""
    return [b.text() for b in lis.ab_box.findChildren(QPushButton)]  # (the old buttons are taken out at once)


def _shown(lis):
    """The blind test's buttons that show (of the 4), by their words."""
    return [b.text() for b in (lis.blind_btn, lis.best_btn, lis.again_btn, lis.blind_stop) if not b.isHidden()]


def _names(lis):
    return {k: label for k, label, *_ in lis.versions()}


def _press(page, key):
    """A key of 1-9 on Make an EQ, as a person presses it."""
    page.setFocus()
    page.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))


def test_blind_test_hides_and_shuffles(card, check):
    page, lis = card.page, card.lis
    own = [k for k, *_ in lis.versions()]
    lis.blind_begin()
    order = list(lis.blind_order)
    texts = _texts(lis)
    first = lis.engine.active if lis.engine else lis.active
    check("blind test: Blind test shows the versions as A, B, C… with no names, in a random sequence of all of them, "
          "the first one (A) playing",
          len(own) == 4 and sorted(order) == sorted(own) and texts == [f"{i + 1}  {chr(65 + i)}" for i in range(4)]
          and first == order[0] and lis.active == order[0], (own, order, texts, first))
    check("blind test: while the names are hidden, This one sounds best and Stop show; Blind test and Try again do "
          "not, nor the line of the pick",
          _shown(lis) == ["This one sounds best", "Stop"] and not lis.blind_said.isVisibleTo(lis), _shown(lis))
    keys = []
    for n, key in enumerate((Qt.Key_2, Qt.Key_4, Qt.Key_1)):
        _press(page, key)
        keys.append(lis.active == order[(1, 3, 0)[n]])
    check("blind test: the keys 1-9 choose by letter (2 is B, 4 is D, 1 is A), not by the versions' own sequence",
          keys == [True, True, True] and _texts(lis) == texts, (keys, order, lis.active))
    orders = set()
    for _ in range(20):
        lis.blind_end()
        lis.blind_begin()
        orders.add(tuple(lis.blind_order))
    check("blind test: each Blind test mixes the versions again (20 starts: more than one sequence, each one of all "
          "the versions)", len(orders) > 1 and all(sorted(o) == sorted(own) for o in orders), len(orders))


def test_a_pick_shows_the_names(card, check):
    page, lis = card.page, card.lis
    lis.blind_begin()
    order, names = list(lis.blind_order), _names(lis)
    _press(page, Qt.Key_2)
    lis.blind_pick()
    texts = _texts(lis)
    want = [f"{i + 1}  {chr(65 + i)} = {names[k]}" for i, k in enumerate(order)]
    check("blind test: This one sounds best shows each version's name after its letter (“A = name”), in the same "
          "sequence", texts == want, (texts, want))
    check("blind test: the line under the buttons says which version was the pick: “You picked B = name”, with no "
          "count in the first round",
          lis.blind_said.isVisibleTo(lis) and lis.blind_said.text() == f"You picked B = {names[order[1]]}"
          and " · " not in lis.blind_said.text() and lis.blind_rounds == 1, lis.blind_said.text())
    check("blind test: after the pick, Try again and Stop show; Blind test and This one sounds best do not",
          _shown(lis) == ["Try again", "Stop"], _shown(lis))
    lis.blind_pick()
    check("blind test: a second This one sounds best in the same round counts nothing",
          lis.blind_rounds == 1 and lis.blind_picks == {order[1]: 1}, (lis.blind_rounds, lis.blind_picks))


def test_try_again_and_the_counts(card, check):
    page, lis = card.page, card.lis
    names = _names(lis)
    lis.blind_begin()
    one = lis.blind_order[0]  # (A in the first round: the version that plays)
    lis.blind_pick()
    lis.blind_again()
    again = (_texts(lis), _shown(lis), lis.active == lis.blind_order[0], sorted(lis.blind_order) == sorted(names))
    check("blind test: Try again hides the names again (A, B, C…), mixed again with A playing; This one sounds best and "
          "Stop show",
          again[0] == [f"{i + 1}  {chr(65 + i)}" for i in range(4)] and again[1] == ["This one sounds best", "Stop"]
          and again[2] and again[3], again)
    _press(page, getattr(Qt, f"Key_{lis.blind_order.index(one) + 1}"))  # (the same version as in the first round)
    lis.blind_pick()
    second = lis.blind_said.text()
    two = next(k for k in lis.blind_order if k != one)
    lis.blind_again()
    _press(page, getattr(Qt, f"Key_{lis.blind_order.index(two) + 1}"))
    lis.blind_pick()
    third = lis.blind_said.text()
    letter = chr(65 + lis.blind_order.index(two))
    check("blind test: from the second round the line also counts how often each version was the pick, the most "
          "picked first (2 of 2, then 2 of 3 and 1 of 3)",
          second.endswith(f" · {names[one]}: 2 of 2 rounds") and second.count(" · ") == 1
          and third == (f"You picked {letter} = {names[two]} · {names[one]}: 2 of 3 rounds · "
                        f"{names[two]}: 1 of 3 rounds")
          and lis.blind_rounds == 3, (second, third))
    lis.blind_end()
    lis.blind_begin()
    check("blind test: a new Blind test starts its counts again",
          lis.blind_rounds == 0 and lis.blind_picks == {} and not lis.blind_said.isVisibleTo(lis),
          (lis.blind_rounds, lis.blind_picks))


def test_stop_gives_the_names_back(card, check):
    page, lis = card.page, card.lis
    own = [f"{i + 1}  {label}" for i, (_k, label, *_r) in enumerate(lis.versions())]
    for picked in (False, True):
        lis.blind_begin()
        if picked:
            lis.blind_pick()
        lis.blind_end()
        check(f"blind test: Stop ({'after' if picked else 'before'} a pick) shows the versions with their names in "
              "their own sequence, hides the line of the pick, and only Blind test shows",
              lis.blind_order is None and _texts(lis) == own and not lis.blind_said.isVisibleTo(lis)
              and _shown(lis) == ["Blind test"], (_texts(lis), own, _shown(lis)))
    _press(page, Qt.Key_2)
    check("blind test: after Stop, the keys 1-9 choose the versions in their own sequence again",
          lis.active == lis.versions()[1][0], lis.active)


def test_one_version_starts_nothing(card, monkeypatch, check):
    from ui import bubble
    lis = card.lis
    told = []
    monkeypatch.setattr(bubble, "tell", lambda anchor, text, *a, **k: told.append((text, k.get("near"))))
    monkeypatch.setattr(lis, "versions", lambda: [("off", "EQ off", [], "meas")])
    lis.blind_begin()
    check("blind test: with one version, Blind test starts nothing and says in a bubble at the button that it needs "
          "two versions",
          lis.blind_order is None and len(told) == 1
          and told[0][0].startswith("Blind test requires two versions. ") and told[0][1] is lis.blind_btn
          and _shown(lis) == ["Blind test"], (told, lis.blind_order, _shown(lis)))


def test_a_version_removed_or_added_during_a_test(card, check):
    lis = card.lis
    lis.blind_begin()
    lis.blind_pick()
    kept = list(lis.pins)
    lis.pins = kept[:-1]  # (the last EQ to compare removed)
    lis.save_pins()
    keys = [k for k, *_ in lis.versions()]
    removed = (sorted(lis.blind_order) == sorted(keys), _texts(lis), lis.active in keys)
    added = lis.add("Blind check 3", [{"type": "PK", "freq": 3500, "gain": 1.5, "q": 2}])
    keys = [k for k, *_ in lis.versions()]
    after = (sorted(lis.blind_order) == sorted(keys), _texts(lis), lis.active in keys)
    lis.blind_end()
    lis.pins = kept
    lis.save_pins()
    check("blind test: an EQ to compare removed during a test: the test goes on with a sequence of the versions that "
          "are left (A, B, C, names hidden), and one of them plays",
          removed == (True, [f"{i + 1}  {chr(65 + i)}" for i in range(3)], True), removed)
    check("blind test: an EQ to compare added during a test: the sequence has it too (A to D, names hidden)",
          added and after == (True, [f"{i + 1}  {chr(65 + i)}" for i in range(4)], True), (added, after))


@pytest.mark.parametrize("defaults", (True, False))
def test_blind_test_hidden_ends_a_test(card, check, defaults):
    from ui import features
    page, lis = card.page, card.lis
    own = [f"{i + 1}  {label}" for i, (_k, label, *_r) in enumerate(lis.versions())]
    sw = types.SimpleNamespace(s={}, save=lambda: None)
    lis.blind_begin()
    lis.blind_pick()
    try:
        features.choose(sw, "custom", [k for k in features.KEYS if k != "hide_names"], defaults=defaults)
        qt.pump(60)
        seen = (lis.blind_order, lis.blind_part.isVisibleTo(lis), lis.blind_said.isVisibleTo(lis), _texts(lis))
    finally:
        features.load({})
        page.features_changed()
        qt.pump(60)
    check(f"blind test: Blind test hidden in Settings › Features (hidden features {'' if defaults else 'not '}at their "
          "defaults) ends a test that runs: the names back in their own sequence, its buttons and its line hidden",
          seen == (None, False, False, own), seen)
    check("blind test: shown again, only Blind test shows, and no test runs",
          lis.blind_order is None and lis.blind_part.isVisibleTo(lis) and _shown(lis) == ["Blind test"],
          (lis.blind_order, _shown(lis)))


def _play(s, title, speed=8.0):
    """Make an EQ's Guide on the step `title`, its demo played to its end (waited for up to 60 s), then the tour
    ended: (whether it ended, the demos' errors)."""
    from ui import guide
    t = guide.start_eq(s.page)
    t.all_chk.setChecked(False)
    try:
        t.go_to_step(next(n for n, st in enumerate(t.steps) if st["title"] == title))
        t.speed = speed
        t.replay()
        ended = s.wait_for(lambda: not t.demo_running, 60)
        return ended, list(t.demo_errors)
    finally:
        t.end()
        qt.pump(200)


@pytest.mark.timeout(300)
def test_the_guide_demo_leaves_the_card_as_it_was(card, monkeypatch, check):
    from ui import tour
    monkeypatch.setattr(tour, "_animations_on", lambda: True)  # (animation effects on: the demo is played, not markers)
    lis = card.lis
    lis.choose("off")
    calls = []
    for name in ("blind_begin", "blind_pick"):
        real = getattr(lis, name)
        monkeypatch.setattr(lis, name, lambda real=real, name=name: (calls.append(name), real())[1])

    def state():
        return (lis.blind_order, lis.revealed, lis.active, lis.picked, _texts(lis), _shown(lis),
                lis.blind_said.isVisibleTo(lis), lis.blind_rounds, dict(lis.blind_picks))
    before = state()
    ended, errors = _play(card.s, "Compare by ear")
    after = state()
    check("guide: the demo of Compare by ear runs a blind test (Blind test, then This one sounds best) and leaves the "
          "card as it was: no test, the version that played, the names, the buttons and no line",
          # (the counts of a stopped test are not shown, and the next Blind test starts them again)
          ended and not errors and calls == ["blind_begin", "blind_pick"] and after[:7] == before[:7],
          (ended, errors, calls, before, after))
    # (a blind test of the person's own in progress: the demo shows no test, and the person's test stays)
    lis.blind_begin()
    lis.blind_pick()
    calls.clear()
    before = state()
    ended, errors = _play(card.s, "Compare by ear")
    after = state()
    check("guide: during a blind test of your own, the demo of Compare by ear starts no test and leaves yours as it "
          "was (its sequence, the names shown, the line and the counts)",
          ended and not errors and calls == [] and after == before, (ended, errors, calls, before, after))
    lis.choose("sel")


def test_a_picked_version_removed_is_not_named_by_its_key(card, check):
    # (the separate check, 2026-12-05: the counts kept a removed version, and the line showed its key; the line of
    # the last pick stayed with the letters of the sequence before)
    lis = card.lis
    kept = list(lis.pins)
    gone = kept[-1]
    lis.blind_begin()
    lis.choose(next(k for k, *_ in lis.versions() if k not in ("off", "sel") and gone["name"] in _names(lis)[k]))
    key = lis.active
    lis.blind_pick()
    lis.pins = kept[:-1]
    lis.save_pins()
    lis.refresh()
    hidden = lis.blind_said.isHidden()
    lis.blind_pick()
    text = lis.blind_said.text()
    lis.blind_end()
    lis.pins = kept
    lis.save_pins()
    lis.refresh()
    check("blind test: a version removed during a test: the line of the last pick goes, and the next line counts "
          "only versions that are there (no key shown)",
          hidden and key not in text and gone["name"] not in text and "of 2 rounds" in text, (hidden, text))
