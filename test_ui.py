"""Offline checks for demo isolation, translated labels and volume boundaries."""
import ast
import http.client
import json
from http.server import ThreadingHTTPServer
import re
import threading
import unittest

import demo
import manage
from cloud import volume_bytes


class InterfaceTests(unittest.TestCase):
    def test_locales_and_confirmation_words(self):
        source = (demo.WEB / "app.js").read_text()
        entries = [json.loads(line.strip().rstrip(",")) for line in
                   source.split("function translationCatalog() {")[-1].splitlines()
                   if line.strip().startswith('["')]
        catalog = dict(entries)
        self.assertEqual(len(catalog), len(entries))
        for key, translations in entries:
            self.assertTrue(key.strip())
            self.assertEqual(len(translations), 2)
            self.assertTrue(all(label.strip() for label in translations))
            for label in translations:
                self.assertNotRegex(label, r"[А-Яа-яЁё]")
        self.assertEqual(catalog["УДАЛИТЬ"], ["DELETE", "删除"])
        labels = re.findall(r"(?<![\w.])t\('([^']*)'\)", source)
        self.assertFalse(set(labels).difference(catalog))
        # Server-side prompts and errors must appear in the same catalog.
        for file in manage.RUNTIME:
            if not file.endswith(".py"):
                continue
            tree = ast.parse((demo.WEB.parent / file).read_text())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Constant) or not isinstance(node.value,str):
                    continue
                text = node.value.strip()
                if text != "с." and re.search(r"[а-яё]",text,re.I):
                    self.assertIn(text, catalog, f"{file} line {node.lineno}")
        for asset in re.findall('src="/(.*?)"', (demo.WEB / "index.html").read_text()):
            self.assertIn("web/" + asset, manage.RUNTIME)

    def test_demo_rejects_writes(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), demo.Demo)
        server.origin = "http://127.0.0.1:%s" % server.server_port
        self.addCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.shutdown)
        client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
        self.addCleanup(client.close)
        for method, path, headers, status in [
            ("GET", "/state", {}, 403), ("GET", "/state", {"X-DJI": demo.TOKEN}, 200),
            ("POST", "/delete", {"X-DJI": demo.TOKEN}, 400)
        ]:
            client.request(method, path, headers=headers)
            response = client.getresponse()
            data = json.load(response)
            self.assertEqual(response.status, status)
            if status == 200:
                self.assertEqual(data["release"], "demo")
                self.assertEqual({item["trip"] for item in data["items"]}, {"North Coast"})

    def test_premium_volume_limits(self):
        self.assertEqual(volume_bytes(3_900_000_000), 3_900_000_000)
        for n in (2,3,7,9,11):
            size = n*3_730_000_000
            limit = volume_bytes(size)
            self.assertTrue(3_700_000_000 <= size-(n-1)*limit <= limit <= 3_900_000_000)
        self.assertLess(volume_bytes(3_900_000_001), 3_900_000_001)
        for size in range(0, 100_000_000_000, 43_111_111):
            self.assertLessEqual(3_700_000_000, volume_bytes(size))
            self.assertLessEqual(volume_bytes(size), 3_900_000_000)
            self.assertEqual(volume_bytes(size, 1_900_000_000), 1_900_000_000)
