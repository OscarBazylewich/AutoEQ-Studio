"""Use on device on Make an EQ (ui\\eq_page.py over switcher\\core.py): the result becomes the device's profile,
switched on, in Equalizer APO's file. Moved from eq_checks.py's ui_checks: one page for the file (the eq_screen
fixture: a stand-in APO folder in the test's own folder and one stand-in device, Headset (EarPods), connected and
playing), with the EQ the old checks had on the card: a quick run saved as "UI check" and brought back with History's Show."""
import os

import pytest

from helpers import eqpage


def _read(path):
    with open(path) as fh:
        return fh.read()


@pytest.fixture(scope="module")
def history_eq(eq_screen):
    """The History EQ on the result card (eq_checks.py lines 1528-1532, 1573-1574 and 1583: a quick run, saved as
    "UI check", brought back with History's Show)."""
    page = eq_screen.page
    page.choose_app("apo")  # (your EQ app as the old checks had chosen it before their run, line 1491)
    eqpage.quick_run(eq_screen)  # (raises when the run makes no result)
    entry = eqpage.save_result(eq_screen, "UI check")
    eqpage.show_from_history(eq_screen, entry)
    return entry


def test_use_on_device(eq_screen, history_eq, check):
    sw, said = eq_screen.sw, eq_screen.said
    rec = eqpage.use_on_device(eq_screen, "UI check")  # (lines 1616-1619: the File name yours, Use on the device)
    sw_text = _read(os.path.join(eq_screen.apo_config, "AutoEQ Studio", "switcher.txt"))
    # was eq_checks.py:1622
    check("ui: Use on device makes the result the device's profile, switched on, in APO's file",
          rec["active"] and sw.profile_name(rec["active"]) == "UI check" and "Include: profiles\\UI check.txt" in sw_text
          and "is now active on Headset (EarPods)" in said[-1], (rec, said[-1:]))
    with open(os.path.join(sw.apo.profiles, sw.profiles()[rec["active"]]["file"]), "rb") as fh:
        raw = fh.read()
    text = eq_screen.page._apo_text("Use on device")
    check("ui: Use on device writes the profile's file byte for byte as Equalizer APO text (CRLF, not CR CR LF)",
          text and raw == text.encode("utf-8") and b"\r\r\n" not in raw, raw[:120])
