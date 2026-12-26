import unittest
from argparse import Namespace
from unittest.mock import patch

import pandas as pd

from batch import resolve_sites


class BatchLimitTests(unittest.TestCase):
    def setUp(self):
        catalog = pd.DataFrame({"site_key": ["a", "b", "c", "d"]})
        self.enterContext(patch("batch.load_sites", return_value=catalog))

    def select(self, limit, shard=None):
        args = Namespace(pilot=False, sites=None, all=True, shard=shard, limit=limit)
        return [site["site_key"] for site in resolve_sites(args)]

    def test_zero_selects_no_sites(self):
        self.assertEqual(self.select(0), [])

    def test_negative_limit_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "--limit"):
            self.select(-1)

    def test_limit_applies_after_sharding(self):
        self.assertEqual(self.select(1, "1/2"), ["b"])
        self.assertEqual(self.select(None, "1/2"), ["b", "d"])
