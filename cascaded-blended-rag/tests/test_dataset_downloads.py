"""The dataset loaders must verify certificates and never keep a broken file."""

import io
from pathlib import Path
import ssl
import sys
import tempfile
import unittest
from unittest import mock

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

import data_loader
import squad_loader
import trec_covid_fast_loader

LOADERS = (
    data_loader.download_and_load_scifact,
    squad_loader.download_and_load_squad,
    trec_covid_fast_loader.load_trec_covid_fast,
)


class Stop(Exception):
    pass


class BrokenResponse(io.BytesIO):
    def read(self, *args):
        raise ConnectionResetError("connection lost")


class DatasetDownloadTests(unittest.TestCase):
    def test_certificates_are_verified(self):
        for loader in LOADERS:
            with self.subTest(loader=loader.__name__), tempfile.TemporaryDirectory() as folder:
                seen = {}

                def fake_urlopen(url, **kwargs):
                    seen.update(kwargs)
                    raise Stop

                with mock.patch("urllib.request.urlopen", fake_urlopen), self.assertRaises(Stop):
                    loader(folder)
                context = seen.get("context") or ssl.create_default_context()
                self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
                self.assertTrue(context.check_hostname)

    def test_interrupted_download_leaves_no_file(self):
        for loader in LOADERS:
            with self.subTest(loader=loader.__name__), tempfile.TemporaryDirectory() as folder:
                with mock.patch("urllib.request.urlopen", lambda url, **kwargs: BrokenResponse()):
                    with self.assertRaises(ConnectionResetError):
                        loader(folder)
                left = [p.name for p in Path(folder).rglob("*") if p.is_file()]
                self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
