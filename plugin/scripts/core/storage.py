"""Close the staged file before publishing, including on Windows."""
import os
import tempfile
from pathlib import Path


def write_complete(path, data, *, overwrite):
    staged = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".shiryo-", delete=False)
    source = Path(staged.name)
    try:
        with staged:
            staged.write(data)
            staged.flush()
            os.fsync(staged.fileno())
        if overwrite:
            os.replace(source, path)
        elif os.name == "nt":
            os.rename(source, path)
        else:
            os.link(source, path)
    finally:
        source.unlink(missing_ok=True)
