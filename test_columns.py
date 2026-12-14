"""Run with python -m unittest test_columns from the repository root."""
import tempfile
import threading
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt, QPoint, QRect
from PySide6.QtWidgets import QApplication

import app
import route
import vision


class ColumnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name)
        for module in (app, route):
            for key in ("HOME", "LEGACY_HOME"):
                replacement = patch.object(module, key, home)
                replacement.start()
                self.addCleanup(replacement.stop)
        self.window = self.open_window()
        self.window.set_dual(True)
        self.left, self.right = self.window.panels

    def open_window(self):
        window = app.Overlay(online=False)
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        window.show()
        self.addCleanup(window.close)
        return window

    def test_same_route_different_progress(self):
        self.left.go(3)
        self.right.go(8)
        self.left.forward()
        self.assertEqual(self.right.i, 8)
        self.assertEqual(self.left.i, 4)
        self.left.choose_mode(route.PDF_MODE)
        self.assertEqual(self.right.mode, "Default")
        self.right.choose_mode(route.PDF_MODE)
        self.left.go(6)
        self.right.go(2)
        self.left.toggle_fold()
        self.assertFalse(self.right.fold)
        restored = self.open_window()
        self.assertEqual([p.i for p in restored.panels], [6, 2])
        self.assertEqual([p.mode for p in restored.panels], [route.PDF_MODE] * 2)

    def test_hidden_column_ignores_pending_capture(self):
        self.right.go(0)
        self.right.enabled = True
        self.right.detector.observe("Castelia")
        self.right.read_epoch = self.right.epoch
        self.right.read = Future()
        self.window.set_dual(False)
        self.window.set_dual(True)
        self.right.read.set_result(("Castelia", "Castelia City"))
        self.window.poll()
        self.assertEqual(self.right.i, 0)

    def test_separate_ocr_engines(self):
        barrier = threading.Barrier(2)
        blank = (bytes(128 * 32 * 3), 128, 32, 128 * 3)

        def engine():
            barrier.wait(timeout=10)
            vision.recognize(blank, ["Castelia"])
            return vision._worker.api

        with ThreadPoolExecutor(2) as workers:
            first = workers.submit(engine)
            second = workers.submit(engine)
            self.assertIsNot(first.result(), second.result())

    def test_shared_frame_and_folded_capture_area(self):
        w = self.window
        self.left.go(0)
        self.right.go(0)
        mid = w.width() // 2
        self.assertEqual(self.left.width(), self.right.width())
        self.assertTrue(w.covers(QRect(w.x()+mid, w.y()+80, 2, 10)))
        self.right.toggle_fold()
        self.application.processEvents()
        image = w.grab().toImage()
        scale = image.devicePixelRatio()
        for x, y, covered in [(mid, 80, True), (mid+50, self.right.height()+20, False),
                              (mid-50, self.right.height()+20, True)]:
            pixel = image.pixelColor(round(x*scale), round(y*scale))
            self.assertEqual(pixel.alpha() > 0, covered)
            self.assertEqual(w.covers(QRect(w.x()+x, w.y()+y, 2, 2)), covered)

    def test_interrupted_animation_keeps_runs_and_opacity(self):
        w = self.window
        w.set_animations(True)
        w.setWindowOpacity(.8)
        self.left.go(2)
        self.right.go(6)
        w.set_dual(False)
        w.toggle_columns()
        w.transition.setCurrentTime(40)
        self.assertTrue(0 < self.right.graphicsEffect().opacity() < 1)
        self.left.exit_button.click()
        w.finish_transition()
        self.assertEqual(w.panels, (self.right,))
        self.assertEqual(w.left.i, 6)
        w.toggle_columns()
        w.set_animations(False)
        self.assertEqual([p.i for p in w.panels], [6, 2])
        self.assertIsNone(w.moving_panel)
        self.assertIsNone(w.right.graphicsEffect())
        self.assertEqual(w.right.pos(), QPoint(app.PANEL_WIDTH+app.PANEL_GAP, 0))
        self.assertAlmostEqual(w.windowOpacity(), .8, places=2)
        self.assertFalse(self.open_window().animations_enabled())

    def test_system_motion_and_menu_override(self):
        w = self.window
        with patch.object(app, "motion_enabled", return_value=False):
            w.toggle_columns()
            self.assertFalse(w.dual)
            self.assertIsNone(w.moving_panel)
            menu = app.Menu(w.left).submenu("Route")
            menu.setAttribute(Qt.WA_DontShowOnScreen, True)
            menu.addAction("Starry Dance")
            menu.show()
            self.assertEqual(menu.windowOpacity(), 1)
            menu.hide()
            w.set_animations(True)
            menu.show()
            menu.fade.setCurrentTime(30)
            self.assertTrue(0 < menu.windowOpacity() < 1)
            menu.hide()
            w.set_animations(None)
            self.assertFalse(self.open_window().animations_enabled())

    def test_guide_button_uses_the_selected_route(self):
        self.right.choose_mode(route.PDF_MODE)
        self.right.go(0)
        self.left.go(0)
        with patch.object(self.window, "refresh") as refresh, patch.object(self.right, "open_pdf") as pdf:
            self.right.syncbtn.click()
            pdf.assert_called_once()
            refresh.assert_not_called()
            self.left.syncbtn.click()
            refresh.assert_called_once()
