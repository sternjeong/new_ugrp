#!/usr/bin/env python3
"""Queue the Korean one-line card text for every lab (or --limit N labs / --lab ID) in the LLM job queue.

Run from the app folder with the same data/db as the server:  python3 tools/enqueue_oneliners.py [--limit 5]
Jobs already done or queued are left alone. Prints how many were queued. The LLM worker answers them.
"""
import argparse
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from curri.curated_catalog import CuratedCatalog  # noqa: E402
from curri.platform import Platform  # noqa: E402
from curri.store import Store  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument('--data-dir', type=Path, default=root / 'data' / 'sunwoo')
parser.add_argument('--db', type=Path, default=root / '.local' / 'curri.sqlite')
parser.add_argument('--local-dir', type=Path, default=root / '.local')
parser.add_argument('--limit', type=int, default=0)
parser.add_argument('--lab', action='append', default=[])
args = parser.parse_args()
catalog = CuratedCatalog(args.data_dir)
P = Platform(Store(args.db), catalog, args.data_dir, args.local_dir, None)
ids = args.lab or sorted(catalog.profiles)
queued = skipped = 0
for lab_id in ids[: args.limit or None]:
    key = P.guide.oneliner_key(lab_id)
    job = P.llm.get(key=key)
    if job and job['status'] in ('done', 'queued', 'running'):
        skipped += 1
        continue
    payload = P.guide.oneliner_payload(lab_id)
    if payload is None:
        skipped += 1
        continue
    P.llm.submit('oneliner', key, payload)
    queued += 1
print(f'queued {queued}, skipped {skipped}')
