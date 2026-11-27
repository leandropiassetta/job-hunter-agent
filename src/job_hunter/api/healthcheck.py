"""Container readiness probe using the configured public Host header."""

from __future__ import annotations

import os
import urllib.request
from urllib.parse import urlsplit


def main() -> None:
    public_base_url = os.environ.get("JOB_HUNTER_PUBLIC_BASE_URL")
    host = urlsplit(public_base_url).netloc if public_base_url else "127.0.0.1"
    request = urllib.request.Request(
        "http://127.0.0.1:8000/api/ready",
        headers={"Host": host},
    )
    with urllib.request.urlopen(request, timeout=2) as response:  # noqa: S310
        if response.status != 200:
            raise RuntimeError("readiness endpoint rejected the container")


if __name__ == "__main__":
    main()
