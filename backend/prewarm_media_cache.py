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
import logging
import os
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
    async for d in db.projects.find({}, {"cover_image": 1, "images": 1}):
        for u in [d.get("cover_image") or "", *(d.get("images") or [])]:
            p = _extract(u)
            if p:
                paths.add(p)
    return sorted(paths)


async def warm_one(path: str, sem: asyncio.Semaphore) -> str:
    # Variants per image: full lightbox size (default) + 300px admin thumbs.
    WIDTHS = [None, 300]
    async with sem:
        missing = [
            (f, w) for w in WIDTHS for f in ("avif", "webp")
            if cached_bytes(path, f, w) is None
        ]
        if not missing:
            return "cached"
        try:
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
            log.info(f"warmed {path} ({len(raw) // 1024} KB source, {len(missing)} variants)")
            return "warmed"
        except Exception as e:
            log.error(f"FAILED {path}: {e}")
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
