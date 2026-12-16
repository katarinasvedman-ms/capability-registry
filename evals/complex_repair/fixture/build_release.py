import gzip
import io
import re
import tarfile
from pathlib import Path


def build():
    root = Path(__file__).resolve().parent
    version = (root / "VERSION").read_text().strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version):
        raise ValueError("invalid VERSION")
    destination = root / "dist" / ("order-service-" + version + ".tar.gz")
    destination.parent.mkdir(exist_ok=True)
    with destination.open("wb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for path in sorted(root.iterdir()):
                    if not path.is_file() or (
                        path.name != "VERSION"
                        and path.suffix not in {".py", ".md", ".json", ".txt", ".log"}
                    ):
                        continue
                    content = path.read_bytes()
                    info = tarfile.TarInfo(path.name)
                    info.size = len(content)
                    info.mode = 0o644
                    info.mtime = 0
                    archive.addfile(info, io.BytesIO(content))
    print(destination.relative_to(root))
    return destination


if __name__ == "__main__":
    build()
