"""Exercise the real loopback browser server and input queue."""

import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pygame

from browser_view import BrowserView


class BrowserViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = BrowserView(port=0)

    @classmethod
    def tearDownClass(cls):
        cls.view.close()

    def test_page_and_rendered_frame_are_served(self):
        with urlopen(self.view.url, timeout=3) as response:
            self.assertIn(b"Human / AI", response.read())
        self.view.publish(pygame.Surface((960, 720)))
        with urlopen(self.view.url + "/frame.png", timeout=3) as response:
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertTrue(response.read().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_browser_inputs_reach_queue_in_order(self):
        list(self.view.drain_events())
        events = [{"type": "keydown", "key": "Enter"}, {"type": "keyup", "key": "Enter"},
                  {"type": "pointerdown", "x": 1188, "y": 200},
                  {"type": "pointermove", "x": 1188, "y": 620},
                  {"type": "pointerup", "x": 1188, "y": 620}]
        for event in events:
            request = Request(self.view.url + "/input", data=json.dumps(event).encode(),
                              headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 204)
        self.assertEqual(list(self.view.drain_events()), events)

    def test_invalid_events_and_non_json_posts_are_rejected(self):
        for data, headers in ((b'{"type":"unknown"}', {"Content-Type": "application/json"}),
                              (b'{"type":"keydown","key":"w"}', {})):
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(self.view.url + "/input", data=data, headers=headers), timeout=3)
            self.assertIn(error.exception.code, (400, 415))
