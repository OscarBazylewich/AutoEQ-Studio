"""The app itself: the tray icon and its menu, the window, the hotkey, watching the devices, Online / Offline.

It lives in the tray: the icon's menu switches the playing device's EQ (its profiles, Off, "EQ off, to compare")
and opens the window or quits; a click on the icon opens the window. Every 1.5 s it reads the devices again (plugged
in or out, another one playing): the window, the menu and the icon follow, and a notice says the EQ of a device that
starts playing. The hotkey goes through the playing device's EQs; the on/off hotkey (2026-10-26) switches its EQ off
for now, to compare, and back (level-matched unless Settings says otherwise: switcher\\core.py's compare_toggle).
start.py makes one (one copy runs at a time).
The app lets its window make Make an EQ ahead while it's open, for someone who has used it (preload_worth_it), and
give its memory back to Windows while it waits in the tray (ui\\window.py's allow_preload); AUTOEQSTUDIO_PRELOAD=0
turns both off (the tests' copies of the app).
"""
import os
import time
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QMessageBox, QSystemTrayIcon

import net
import paths
import userfiles
from switcher import core
from switcher.core import shown
from ui import icons, theme, winsys

POLL_MS = 1500
# (the notice of either hotkey on a device with no profiles: one text for both, the text survey, 2026-11-24)
NO_PROFILES = "No profiles for this device. Open Devices to add one."



def trial_words(sw, key):
    """The tray menu's line for a 5-minute EQ: short (the UI audit, 2026-11-08: it was 740 px wide; the words of the
    text survey, 2026-11-24); the device's name when it isn't the active one (key), whose EQs the menu lists."""
    t = sw.trial
    left = max(0, int(t["until"] - time.time()))
    where = "" if t["key"] == key else f" on {shown(sw.record(t['key']))}"
    return f"5-min preview{where}: {left // 60}:{left % 60:02d} left"

class App:
    def __init__(self, qapp, show):
        self.qapp, self.hotkey_problem, self.onoff_problem = qapp, "", ""
        first = not os.path.exists(paths.SETTINGS)
        self.sw = core.make(paths.SETTINGS)
        if first:  # (a new install shows the simple app: Settings › Features)
            from ui import features
            features.first_start(self.sw.s)
            self.sw.save()  # (kept at once: nothing else may save before the app closes)
        self.brought = 0
        if first and self.sw.apo.found:  # (the first start: EQ Switcher's profiles and choices, when it was used)
            try:
                self.brought = self.sw.bring_over(paths.EQ_SWITCHER_SETTINGS,
                                                  os.path.join(self.sw.apo.config, paths.EQ_SWITCHER_FOLDER, "profiles"))
            except OSError:
                traceback.print_exc()
            if self.brought:
                print(f"Brought over {self.brought} profiles and the devices' choices from EQ Switcher")
        net.set_offline(self.sw.s.get("offline", False))
        theme.apply(qapp)
        from ui.window import Window
        self.win = Window(self.sw, self)
        self.win.hotkey_changed.connect(self.set_hotkey)
        self.win.onoff_hotkey_changed.connect(self.set_onoff_hotkey)
        if os.environ.get("AUTOEQSTUDIO_PRELOAD") != "0":
            self.win.allow_preload(self.preload_worth_it)

        self.tray = QSystemTrayIcon(icons.app_icon(), qapp)
        self.menu = QMenu()
        # (its headings, the device playing and the EQ being tried, are drawn readable, not in the grey of an item
        # that can't be chosen: theme_sheet's menus rule, for every menu's notes; the name only tells it apart)
        self.menu.setObjectName("tray")
        self.menu.aboutToShow.connect(self.build_menu)
        # (the 5-minute EQ's time changes each second while the menu is open)
        self._menu_timer = QTimer(self.menu, interval=1000, timeout=self._menu_time)
        self.menu.aboutToShow.connect(self._menu_timer.start)
        self.menu.aboutToHide.connect(self._menu_timer.stop)
        self._trial_line = None
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda why: why == QSystemTrayIcon.Trigger and self.win.show_front())
        self.tray.show()

        self.hotkey = winsys.Hotkey(self.on_hotkey)
        self.set_hotkey(self.sw.s.get("hotkey") or "", save=False)
        self.onoff_key = winsys.Hotkey(self.on_onoff)
        self.set_onoff_hotkey(self.sw.s.get("onoff_hotkey") or "", save=False)
        self.sw.listeners.append(self.changed)
        if not self.sw.problem:  # (APO's file as the settings say, in case it was changed or removed; not when the
            self.sw.apply()      # settings couldn't be read: every EQ would go off)
        else:
            QTimer.singleShot(0, lambda: QMessageBox.warning(None, "AutoEQ Studio", self.sw.problem))
        self.update_tray_icon()
        self.timer = QTimer()
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        if show:
            self.win.show_front()

    @staticmethod
    def preload_worth_it():
        """Is Make an EQ made ahead while the window is open (ui\\window.py)? Only for someone who has opened it before
        (its settings file is in the data folder: the EQ part writes it as it first opens, eq\\paths.py SETTINGS_PATH)
        and has no older files waiting to be moved: a first opening's question, AutoEQ Local's files brought over and
        the samples put in your folders stay on the click."""
        try:
            if not os.path.isfile(os.path.join(paths.DATA, "eq", "settings.json")):
                return False
            pairs, sources = userfiles.old_places()
        except OSError:
            return False
        return not pairs and not sources

    # ---------------------------------------------------------------- devices and changes
    def poll(self):
        try:
            self.sw.refresh()
        except Exception:
            traceback.print_exc()
        if self.sw.trial and time.time() >= self.sw.trial["until"]:
            self.end_trial(False)
        # a hotkey Windows refused (EQ Switcher still running has it, say) is tried again until it's free
        # (only the saved one, while it isn't registered: a new one refused keeps its note, the saved one still works)
        saved = self.sw.s.get("hotkey")
        if self.hotkey_problem and saved and self.hotkey.current != saved and self.hotkey.set(saved):
            self.hotkey_problem = ""
            self.win.render_settings()
        saved = self.sw.s.get("onoff_hotkey")
        if self.onoff_problem and saved and self.onoff_key.current != saved and self.onoff_key.set(saved):
            self.onoff_problem = ""
            self.win.render_settings()

    def changed(self, what, info):
        self.update_tray_icon()
        if not self.sw.s["notify"]:
            return
        if what == "devices" and info.get("playing_changed"):
            key, rec = self.sw.playing()
            if key and (rec["profiles"] or rec["active"]):
                self.tray_message(shown(rec), self.eq_text(rec))

    def eq_text(self, rec):
        c = self.sw.compare
        if c and self.sw.record(c["key"]) is rec:
            return "Compare: EQ off" + ("" if not c["matched"] else " (level match skipped)" if c.get("louder")
                                        else " (same level)")
        t = self.sw.trial
        if t and self.sw.record(t["key"]) is rec:
            return f"5-min preview: {t['name']}"
        name = self.sw.profile_name(rec["active"])
        return f"EQ: {name}" if name else "EQ off"

    def end_trial(self, keep=False):
        """A trial over (its time up, or Keep it / Don't keep it): kept as a profile, or the device's own EQ back."""
        t = self.sw.trial
        if not t:
            return
        try:
            self.sw.end_trial(keep)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self.win, "Use for 5 minutes", f"Couldn't save preview as a profile: {e}")
            self.sw.end_trial(False)
            return
        rec = self.sw.record(t["key"])
        if rec and self.sw.s["notify"]:
            self.tray_message(shown(rec), f"Saved “{t['name']}” as a profile" if keep else
                              f"5-min preview “{t['name']}” ended. {self.eq_text(rec)}.")

    def add_profile_for(self, key):
        """The tray's "Add a profile…", under the playing device: Devices, on that device (it opened on the device
        clicked last)."""
        self.win.selected = key
        self.win.show_page("devices")
        self.win.render_all()
        self.win.show_front()

    def update_tray_icon(self):
        """The tray icon and its tooltip: the device playing and its EQ (blue: an EQ on; grey: off)."""
        key, rec = self.sw.playing()
        name = self.sw.profile_name(rec["active"]) if rec else None
        trying = bool(rec and self.sw.trial and self.sw.trial["key"] == key)  # (a trial plays: blue too)
        off = bool(rec and self.sw.compare and self.sw.compare["key"] == key)  # (off for now: grey)
        self.tray.setIcon(icons.app_icon(on=(bool(name) or trying) and not off))
        self.tray.setToolTip("AutoEQ Studio\n" + (f"{shown(rec)}\n{self.eq_text(rec)}" if rec else "No active device"))

    def tray_message(self, title, text):
        self.tray.showMessage(title, text, icons.app_icon(), 4000)

    # ---------------------------------------------------------------- the tray menu
    def build_menu(self):
        m = self.menu
        m.clear()
        # (Open first, the default (semibold: theme_sheet), as the icon's own click: as Windows' tray menus have it;
        # Quit alone at the end)
        m.setDefaultAction(m.addAction("Open AutoEQ Studio", self.win.show_front))
        m.addSeparator()
        t = self.sw.trial
        key, rec = self.sw.playing()
        self._trial_line = None
        if t:
            self._trial_line = m.addAction(trial_words(self.sw, key))
            self._trial_line.setEnabled(False)
            m.addAction("Keep it", lambda: self.end_trial(True))
            m.addAction("Don't keep it", lambda: self.end_trial(False))  # (the trial bar's words: one act, UI-RULES 16)
            m.addSeparator()
        if rec:
            head = m.addAction(shown(rec))
            head.setEnabled(False)
            # (one EQ at a time: a group, its selected item with a dot, as File Explorer's Sort by; EQ off, to compare
            # keeps its check mark: the UI audit, 2026-11-08. During a 5-minute EQ on this device, it has the dot)
            trying = bool(t and t["key"] == key)
            group = QActionGroup(m)
            group.setExclusive(True)
            choices = [(None, "Off")] + [(pid, self.sw.profile_name(pid)) for pid in rec["profiles"]]
            for pid, name in choices:
                a = QAction(name, m)
                a.setCheckable(True)
                a.setActionGroup(group)
                a.setChecked(rec["active"] == pid and not trying)
                a.triggered.connect(lambda _=False, pid=pid, key=key: self.set_active_profile(key, pid))
                m.addAction(a)
            if trying:
                a = QAction(f"5-min preview: {t['name']}", m)
                a.setCheckable(True)
                a.setActionGroup(group)
                a.setChecked(True)  # (no tooltip of its own: a QMenu does not show one; the text survey, 2026-11-24)
                m.addAction(a)
            if not rec["profiles"]:
                a = m.addAction("Add a profile…")
                a.triggered.connect(lambda _=False, k=key: self.add_profile_for(k))
            comparing = bool(self.sw.compare and self.sw.compare["key"] == key)
            if comparing or self.sw.eq_file(key):  # (the on/off hotkey's, from the menu too)
                m.addSeparator()  # (an act for now, apart from the group of EQs: Gemini's UI review, finding 12)
                hk = self.sw.s.get("onoff_hotkey")
                a = QAction("EQ off, to compare" + (f"\t{hk}" if hk else ""), m)
                a.setCheckable(True)
                a.setChecked(comparing)
                a.triggered.connect(lambda _=False: self.on_onoff())
                m.addAction(a)
        else:
            m.addAction("No active device").setEnabled(False)
        m.addSeparator()
        m.addAction("Exit AutoEQ Studio", self.quit)

    def _menu_time(self):
        a = self._trial_line
        if a is None or not self.sw.trial:
            return
        try:
            a.setText(trial_words(self.sw, self.sw.playing()[0]))
        except RuntimeError:  # (the menu was made again meanwhile)
            self._trial_line = None

    def set_active_profile(self, key, pid):
        if self.sw.set_active(key, pid) and self.sw.s["notify"]:
            rec = self.sw.record(key)
            self.tray_message(shown(rec), self.eq_text(rec))

    def on_hotkey(self):
        key, rec = self.sw.playing()
        if not rec:
            return
        if not rec["profiles"]:
            self.tray_message(shown(rec), NO_PROFILES)
            return
        self.sw.cycle(key)
        if self.sw.s["notify"]:
            self.tray_message(shown(rec), self.eq_text(rec))

    def on_onoff(self):
        """The on/off hotkey (and the tray's "EQ off, to compare"): the playing device's EQ off for now, and back; a
        notice says which (and how much quieter "off" plays, level-matched)."""
        key, rec = self.sw.playing()
        if not rec:
            return
        try:
            got = self.sw.compare_toggle(key)
        except OSError as e:
            self.tray_message(shown(rec), f"Couldn't change EQ: {e}")
            return
        if got is None:
            self.tray_message(shown(rec), NO_PROFILES)
        elif self.sw.s["notify"]:
            self.tray_message(shown(rec), self.compare_text(got))

    def compare_text(self, got):
        """The on/off hotkey's notice."""
        if got[0] == "on":
            return f"EQ on: {got[1]}" if got[1] else "EQ on"
        c, hk = got[1], self.sw.s.get("onoff_hotkey") or "the on/off hotkey"
        back = f"Press {hk} to turn back on."
        if not c["matched"]:
            return f"EQ off to compare. {back}"
        # (level-matched: how much lower "off" plays. An EQ louder than none isn't matched (switcher\core.py: "off"
        # never plays louder), so no number then (it read "0.0 dB lower"), only the sentence about clipping: the
        # owner, 2026-11-25)
        extra = (" Level match skipped to avoid clipping." if c["louder"] else "") \
            + (" (Approximate level match: some filters couldn't be measured.)" if not c["complete"] else "")
        lower = "" if c["louder"] else f" ({abs(c['db'] or 0):.1f} dB lower)"
        return f"EQ off to compare{lower}. {back}{extra}"

    def set_hotkey(self, text, save=True):
        self._set_key("hotkey", self.hotkey, text, save)

    def set_onoff_hotkey(self, text, save=True):
        self._set_key("onoff_hotkey", self.onoff_key, text, save)

    def _set_key(self, setting, hotkey, text, save):
        """A hotkey registered with Windows (the setting "hotkey" or "onoff_hotkey"), its problem said in Settings."""
        ok = hotkey.set(text)
        problem = "" if ok else (
            f"Add Ctrl, Alt, or Win to {text}. Using {text} alone blocks it in other apps."
            if not winsys.to_windows(text) and winsys.to_windows("Ctrl+" + text) else
            f"Windows rejected {text}. Another app or hotkey may already use it. Try a different combination.")
        setattr(self, "hotkey_problem" if setting == "hotkey" else "onoff_problem", problem)
        if save:
            self.sw.set(setting, text if ok else self.sw.s.get(setting, ""))
            if not ok:
                hotkey.set(self.sw.s.get(setting) or "")
        self.win.render_settings()

    # ---------------------------------------------------------------- starting with Windows, quitting
    @staticmethod
    def autostart_on():
        return winsys.autostart_on()

    def set_autostart(self, on):
        try:
            winsys.set_autostart(on)
        except OSError as e:
            QMessageBox.warning(self.win, "Start with Windows", f"Couldn't update setting: {e}")
        self.sw.set("autostart", winsys.autostart_on())

    def set_offline(self, on):
        """Online / Offline (the top bar, Settings): saved, and the whole app follows (net.py). No message: the
        button of the top bar shows the state (the text survey, 2026-11-23)."""
        net.set_offline(on)
        self.sw.set("offline", bool(on))

    def restart(self):
        """Quit and start again (after a restore: everything loaded changed). The new copy waits for this one."""
        import sys
        from PySide6.QtCore import QProcess
        start = os.path.join(paths.APP, "start.py")
        QProcess.startDetached(sys.executable, [start, "--restarted"] + (["--tray"] if not self.win.isVisible() else []))
        self.quit()

    def quit(self):
        self.sw.compare_end()  # (off for now ends with the app: its device's EQ back in APO's file)
        if self.sw.trial:  # (a trial ends with the app: its device's own EQ back)
            self.sw.end_trial(False)
        self.hotkey.set("")
        self.onoff_key.set("")
        self.tray.hide()
        self.qapp.quit()
