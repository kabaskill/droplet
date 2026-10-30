"""Explicit BKG downloads for local discovery; never invoked by API requests."""

import argparse
import os
from pathlib import Path
import zipfile
import requests

GN250 = (
    "https://daten.gdz.bkg.bund.de/produkte/sonstige/gn250/aktuell/gn250.utm32s.csv.zip"
)
VG250 = "https://sgx.geodatenzentrum.de/wfs_vg250"


def download(url, target, *, params=None, limit=100_000_000):
    temporary = target.with_suffix(target.suffix + ".part")
    try:
        with requests.get(
            url, params=params, stream=True, timeout=(10, 60)
        ) as response:
            response.raise_for_status()
            length = 0
            with temporary.open("wb") as output:
                for block in response.iter_content(65536):
                    length += len(block)
                    if length > limit:
                        raise ValueError("download_limit_exceeded")
                    output.write(block)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def prepare(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / "gn250.zip"
    download(GN250, archive, limit=50_000_000)
    with zipfile.ZipFile(archive) as zipped:
        members = [m for m in zipped.infolist() if Path(m.filename).name == "GN250.csv"]
        if len(members) != 1 or members[0].file_size > 150_000_000:
            raise ValueError("unexpected_gn250_archive")
        temporary = directory / "GN250.csv.part"
        temporary.write_bytes(zipped.read(members[0]))
        os.replace(temporary, directory / "GN250.csv")
    download(
        VG250,
        directory / "bkg-gem.json",
        params=dict(
            service="WFS",
            version="2.0.0",
            request="GetFeature",
            typeNames="vg250:vg250_gem",
            outputFormat="application/json",
            srsName="EPSG:4326",
        ),
    )
    print(
        "Downloaded BKG GN250 and VG250. Run place_import to validate and promote atomically."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    args = parser.parse_args()
    prepare(args.directory)
