"""Checks for the safety guards that need no real window or browser.

Run:  .venv\\Scripts\\python -m unittest tests.test_safety -v
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gui_core as g      # noqa: E402
import web_core as wc     # noqa: E402


class FakeWin:
    def __init__(self, name, pid=1, handle=111):
        self.Name, self.ProcessId, self.NativeWindowHandle = name, pid, handle


class AllowedWindows(unittest.TestCase):
    def setUp(self):
        g._win_cache.clear()

    def tearDown(self):
        g._win_cache.clear()

    def _allow(self, names):
        return mock.patch.object(g, "config_flag",
                                 lambda k, d: names if k == "allowed_windows" else d)

    def test_refused_window_is_refused_every_time(self):
        w = FakeWin("Secret app")
        with self._allow(["電卓"]), mock.patch.object(g, "exe_name", return_value="secret.exe"), \
                mock.patch.object(g, "_find_window_once", return_value=w), \
                mock.patch.object(g, "_window_text", return_value="Secret app"):
            for _ in range(2):
                with self.assertRaises(g.GuiError) as e:
                    g.find_window("Secret")
                self.assertEqual(e.exception.code, "not_allowed")
            self.assertNotIn("Secret", g._win_cache)       # a refused window is never remembered

    def test_remembered_window_is_checked_again(self):
        w = FakeWin("電卓")
        with mock.patch.object(g, "exe_name", return_value="calc.exe"), \
                mock.patch.object(g, "_cached_window", return_value=w):
            with self._allow(["電卓"]):
                self.assertIs(g.find_window("電卓"), w)
            with self._allow(["メモ帳"]):                     # the list was edited: the remembered window is refused
                with self.assertRaises(g.GuiError):
                    g.find_window("電卓")


class KeyStepWindow(unittest.TestCase):
    def test_key_goes_to_the_batch_window(self):
        with mock.patch.object(g, "find_window", return_value=FakeWin("電卓")), \
                mock.patch.object(g, "press", return_value={"ok": True}) as press:
            g.run([{"window": "電卓"}, {"key": "enter"}])
            self.assertEqual(press.call_args.args[1], "電卓")

    def test_step_window_still_wins(self):
        with mock.patch.object(g, "find_window", return_value=FakeWin("x")), \
                mock.patch.object(g, "press", return_value={"ok": True}) as press:
            g.run([{"key": "enter", "window": "メモ帳"}], window="電卓")
            self.assertEqual(press.call_args.args[1], "メモ帳")


class KeysMakeText(unittest.TestCase):
    def test_cases(self):
        for keys in ("a", "a b c", "shift+a", "ctrl+v", "shift+insert", "tab x"):
            self.assertTrue(g._keys_make_text(keys), keys)
        for keys in ("enter", "tab tab enter", "ctrl+a", "ctrl+s", "alt+f4", "down", "escape"):
            self.assertFalse(g._keys_make_text(keys), keys)


class DesktopPasswordGuard(unittest.TestCase):
    def _env(self, focused_pw):
        return [mock.patch.object(g, "find_window", return_value=FakeWin("App")),
                mock.patch.object(g, "activate", return_value=True),
                mock.patch.object(g, "_focused_is_password", return_value=focused_pw),
                mock.patch.object(g, "_paste"),
                mock.patch.object(g.pyautogui, "press"),
                mock.patch.object(g.pyautogui, "hotkey"),
                mock.patch.object(g, "log_action")]

    def _run(self, focused_pw, fn):
        ps = self._env(focused_pw)
        for p in ps:
            p.start()
        try:
            return fn()
        finally:
            for p in ps:
                p.stop()

    def test_type_into_focused_password_is_refused(self):
        with self.assertRaises(g.GuiError) as e:
            self._run(True, lambda: g.type_text("secret"))
        self.assertEqual(e.exception.code, "password_field")

    def test_type_into_focused_normal_field_works(self):
        self.assertTrue(self._run(False, lambda: g.type_text("hello"))["ok"])

    def test_key_text_into_password_is_refused(self):
        with self.assertRaises(g.GuiError):
            self._run(True, lambda: g.press("a b c", "App"))
        with self.assertRaises(g.GuiError):
            self._run(True, lambda: g.press("ctrl+v", "App"))

    def test_navigation_keys_in_password_field_work(self):
        self.assertTrue(self._run(True, lambda: g.press("tab enter", "App"))["ok"])


class FakeFrame:
    def __init__(self, pw=False, boom=False):
        self.pw, self.boom = pw, boom

    def evaluate(self, js):
        if self.boom:
            raise RuntimeError("detached")
        return self.pw


class WebFocusedPassword(unittest.TestCase):
    def test_any_frame(self):
        page = mock.Mock(frames=[FakeFrame(), FakeFrame(boom=True), FakeFrame(pw=True)])
        self.assertTrue(wc._focused_is_password(page))

    def test_none(self):
        page = mock.Mock(frames=[FakeFrame(), FakeFrame(boom=True)])
        self.assertFalse(wc._focused_is_password(page))


if __name__ == "__main__":
    unittest.main()
