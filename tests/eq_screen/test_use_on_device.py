"""Use on device on Make an EQ (ui\\eq_page.py over switcher\\core.py): the result becomes the device's profile,
switched on, in Equalizer APO's file. One page for the file (the eq_screen
fixture: a stand-in APO folder in the test's own folder and one stand-in device, Headset (EarPods), connected and
playing), with an EQ on the card: a quick run saved as "UI check" and brought back with History's Show."""
import os

import pytest

from helpers import eqpage


def _read(path):
    with open(path) as fh:
        return fh.read()


@pytest.fixture(scope="module")
def history_eq(eq_screen):
    """The History EQ on the result card (a quick run, saved as "UI check", brought back with History's Show)."""
    page = eq_screen.page
    page.choose_app("apo")
    eqpage.quick_run(eq_screen)  # (raises when the run makes no result)
    entry = eqpage.save_result(eq_screen, "UI check")
    eqpage.show_from_history(eq_screen, entry)
    return entry


def test_use_on_device(eq_screen, history_eq, check):
    sw, said = eq_screen.sw, eq_screen.said
    rec = eqpage.use_on_device(eq_screen, "UI check")  # (lines 1616-1619: the File name yours, Use on the device)
    sw_text = _read(os.path.join(eq_screen.apo_config, "AutoEQ Studio", "switcher.txt"))
    check("ui: Use on device makes the result the device's profile, switched on, in APO's file",
          rec["active"] and sw.profile_name(rec["active"]) == "UI check" and "Include: profiles\\UI check.txt" in sw_text
          and "is now active on Headset (EarPods)" in said[-1], (rec, said[-1:]))
    with open(os.path.join(sw.apo.profiles, sw.profiles()[rec["active"]]["file"]), "rb") as fh:
        raw = fh.read()
    text = eq_screen.page._apo_text("Use on device")
    check("ui: Use on device writes the profile's file byte for byte as Equalizer APO text (CRLF, not CR CR LF)",
          text and raw == text.encode("utf-8") and b"\r\r\n" not in raw, raw[:120])


def test_use_on_device_says_when_apo_is_not_linked(eq_screen, history_eq, monkeypatch, check):
    sw, said = eq_screen.sw, eq_screen.said
    monkeypatch.setattr(sw.apo, "includes_studio", lambda: False)
    eqpage.use_on_device(eq_screen, "UI check, not linked")
    check("ui: Use on device with Equalizer APO not linked to the app says so in a sentence of its own, and where "
          "to click",
          said[-1].endswith("is now active on Headset (EarPods). Equalizer APO isn't linked to AutoEQ Studio. Click "
                            "Add AutoEQ Studio to APO… in Devices."), said[-1:])


def test_a_long_name_with_a_period_keeps_its_length(check):
    # (the profile's file is named after the EQ, 80 characters at most: the text after a period in the name was
    # taken for the file's extension and kept past the 80, "… Mk.II (best fit)")
    from ui.eq_page_result import EqResult
    name = "Sennheiser HD 600 " + "x" * 60 + " Mk.II"
    seen = []
    EqResult._with_temp_file("Preamp: 0 dB\n", name, lambda path: seen.append(os.path.basename(path)))
    check("ui: a profile's file from a long name with a period is the name's first 80 characters and .txt",
          seen == [name[:80] + ".txt"], seen)
