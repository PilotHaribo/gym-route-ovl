"""Run with python -m unittest test_columns from the repository root."""
import tempfile
import threading
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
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
