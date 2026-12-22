import unittest

from lare import MODEL_VERSION, __version__


class PackageEntryTests(unittest.TestCase):
    def test_package_version_metadata_is_available(self) -> None:
        self.assertEqual(__version__, "0.1.0")
        self.assertEqual(MODEL_VERSION, "heuristic-0.1.0")


if __name__ == "__main__":
    unittest.main()
