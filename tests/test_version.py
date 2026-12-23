import importlib.metadata

import rtflite


def test_version_matches_installed_package():
    assert rtflite.__version__ == importlib.metadata.version("rtflite")
