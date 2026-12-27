"""Bounded OpenF1 downloads with immutable local response snapshots."""

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://api.openf1.org/v1/"


class OpenF1:
    """Fetch one filtered endpoint at a time, reusing validated cache entries."""

    def __init__(self, root: Path, refresh: bool = False):
        self.root = root / "raw"
        self.refresh = refresh
        self.http = requests.Session()
        retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
        self.http.mount("https://", HTTPAdapter(max_retries=retry))
        self.last = 0.0

    def get(self, endpoint: str, **filters: object) -> tuple:
        """Return records and provenance. Refuse unfiltered or oversized requests."""
        if not filters or not endpoint.replace("_", "").isalpha():
            raise ValueError("Expected a filtered endpoint")
        url = BASE + endpoint + "?" + urlencode(sorted(filters.items()))
        folder = self.root / endpoint / hashlib.sha256(url.encode()).hexdigest()
        index = folder / "latest.json"
        if index.exists() and not self.refresh:
            meta = json.loads(index.read_text())
            body = (folder / (meta["sha256"] + ".json")).read_bytes()
            if meta["url"] != url or hashlib.sha256(body).hexdigest() != meta["sha256"]:
                raise ValueError(f"Invalid cache for {url}, retry with --refresh")
            return json.loads(body), meta

        time.sleep(max(0, self.last + 2.1 - time.monotonic()))
        self.last = time.monotonic()
        with self.http.get(url, timeout=(8, 30), stream=True) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > 16 * 1024**2:
                    raise ValueError("Response exceeds 16 MiB")
        rows = json.loads(body)
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
            raise ValueError(f"Missing or malformed records at {url}")
        digest = hashlib.sha256(body).hexdigest()
        meta = dict(url=url, sha256=digest, retrieved=datetime.now(timezone.utc).isoformat())
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / (digest + ".json")
        temp = folder / "response.tmp"
        temp.write_bytes(body)
        temp.replace(target)
        temp.write_text(json.dumps(meta))
        temp.replace(index)
        return rows, meta
