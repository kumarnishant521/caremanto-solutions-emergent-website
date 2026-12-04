"""
One-off media-cache warmer.

Every gallery/project image stored in Emergent Object Storage is fetched
ONCE, downscaled + encoded to AVIF and WebP, and written to MEDIA_CACHE_DIR.
After this run, `/api/files/...` serves those images straight from disk —
no 15s upstream fetch, no 20MB originals.

Safe to re-run: images already cached in both formats are skipped.

Usage:  python prewarm_media_cache.py
"""
import asyncio
import json
import logging
import os
import re
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
load_dotenv(Path(__file__).parent / ".env")

from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from emergent_storage import get_object_stream  # noqa: E402
from media_transcoder import cached_bytes, transcode_image_bytes, write_cache  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("prewarm")

PREFIX = "/api/files/"


def _extract(url: str) -> str:
    """DB rows store absolute URLs (https://host/api/files/<path>) — return
    the <path> part regardless of the host prefix."""
    if not url or PREFIX not in url:
        return ""
    return url.split(PREFIX, 1)[1]


async def collect_paths(db) -> list:
    paths = set()
    async for d in db.gallery.find({}, {"image": 1}):
        p = _extract(d.get("image") or "")
        if p:
            paths.add(p)
    async for d in db.projects.find({}, {"cover_image": 1, "images": 1, "before_images": 1, "after_images": 1, "story_blocks": 1}):
        for u in [d.get("cover_image") or "", *(d.get("images") or []),
                  *(d.get("before_images") or []), *(d.get("after_images") or [])]:
            p = _extract(u)
            if p:
                paths.add(p)
        # story blocks embed image URLs inside dicts — scan the JSON
        for m in re.findall(r'/api/files/[^"\s]+', json.dumps(d.get("story_blocks") or [])):
            paths.add(m)
    return sorted(paths)


async def warm_one(path: str, sem: asyncio.Semaphore) -> str:
    # Variants per image: every ladder width the frontend can request
    # (admin thumbs 200/300/400, tiles 600/800, home/works 1200, lightbox
    # 1600) plus the default full-size (None → 2560px) — in both formats.
    WIDTHS = [None, 200, 300, 400, 600, 800, 1200, 1600]
    async with sem:
        missing = [
            (f, w) for w in WIDTHS for f in ("avif", "webp")
            if cached_bytes(path, f, w) is None
        ]
        if not missing:
            return "cached"
        try:
            # Fast path: the full-size derivative is already cached and only
            # smaller widths are missing — downscale from the 2560px cache
            # entry instead of re-fetching the 15-20 MB original upstream.
            base = cached_bytes(path, "avif", None)
            if base is not None and all(w is not None for _f, w in missing):
                raw = base
            else:
                upstream, _ctype = await get_object_stream(path)
                buf = bytearray()
                async for chunk in upstream.aiter_bytes(256 * 1024):
                    buf.extend(chunk)
                await upstream.aclose()
                client = getattr(upstream, "_caremanto_client", None)
                if client is not None:
                    try:
                        await client.aclose()
                    except Exception:
                        pass
                raw = bytes(buf)
            for fmt, w in missing:
                data, _mime = await asyncio.to_thread(transcode_image_bytes, raw, fmt, w)
                write_cache(path, fmt, data, w)
            log.info(f"warmed {path} ({len(missing)} variants)")
            return "warmed"
        except Exception as e:
            log.error(f"FAILED {path}: {e!r}")
            return "failed"


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    paths = await collect_paths(db)
    log.info(f"{len(paths)} stored images discovered")
    sem = asyncio.Semaphore(4)
    results = await asyncio.gather(*(warm_one(p, sem) for p in paths))
    log.info(f"DONE: {dict(Counter(results))}")


if __name__ == "__main__":
    asyncio.run(main())
