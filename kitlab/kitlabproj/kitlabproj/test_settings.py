from tempfile import TemporaryDirectory
from pathlib import Path

from .settings import *


# file-backed sqlite exercises the same write locking as the application database
_test_directory = TemporaryDirectory(prefix="kitlab-tests-")
DATABASES = {"default": {**DATABASES["default"], "TEST": {"NAME": str(Path(_test_directory.name) / "test.sqlite3")}}}
