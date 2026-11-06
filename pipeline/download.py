"""Download the approved free UCI workbook; never overwrite an existing raw file."""

import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

URL = 'https://archive.ics.uci.edu/static/public/352/online%2Bretail.zip'
WORKBOOK = 'Online Retail.xlsx'
EXPECTED_SHA256 = '43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d'


def download(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / WORKBOOK
    if target.exists():
        with target.open('rb') as handle:
            if hashlib.file_digest(handle, 'sha256').hexdigest() != EXPECTED_SHA256:
                raise ValueError('Existing workbook has an unexpected checksum; preserved without overwrite')
        return target
    with tempfile.TemporaryDirectory(dir=destination) as temporary:
        archive = Path(temporary) / 'source.zip'
        with urlopen(URL, timeout=120) as response, archive.open('wb') as handle:
            shutil.copyfileobj(response, handle)
        workbook = Path(temporary) / WORKBOOK
        with ZipFile(archive) as zipped, zipped.open(WORKBOOK) as source, workbook.open('wb') as handle:
            shutil.copyfileobj(source, handle)
        with workbook.open('rb') as handle:
            if hashlib.file_digest(handle, 'sha256').hexdigest() != EXPECTED_SHA256:
                raise ValueError('Upstream checksum changed; review the source before using it')
        # Exclusive creation protects an existing file if another download finished meanwhile.
        with workbook.open('rb') as source, target.open('xb') as handle:
            shutil.copyfileobj(source, handle)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('data/raw'))
    print(download(parser.parse_args().directory))
