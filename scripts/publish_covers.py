"""Store approved covers at their permanent RGBKnights R2 URLs."""

from hashlib import sha256
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen


R2_HOST = "art.rgbknights.com"
R2_ORIGIN = f"https://{R2_HOST}"
R2_BUCKET = "story-computing-machine"
USER_AGENT = "StorytellingMachineCoverPublisher/1.0"


def catalog_cover_key(slug: str, url: str) -> str | None:
    origin = f"{R2_ORIGIN}/"
    if not url.startswith(origin + "story-covers/"):
        return None
    key = url.removeprefix(origin)
    if not re.fullmatch(rf"story-covers/{re.escape(slug)}\.[0-9a-f]{{64}}\.png", key):
        raise ValueError(f"Invalid R2 cover URL for {slug}: {url}")
    return key


def cloudflare(url: str, token: str, *, png: bytes | None = None) -> dict:
    headers = {"User-Agent": USER_AGENT}
    if png is not None:
        headers["Content-Type"] = "image/png"
        headers["Cache-Control"] = "public, max-age=31536000, immutable"
    request = Request(url, data=png, method="GET" if png is None else "PUT", headers=headers)
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    if not result["success"]:
        raise ValueError(f"Cloudflare R2 rejected the cover request: {result.get('errors', [])}")
    return result["result"]


def verify_cover(url: str, digest: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/png"})
    with urlopen(request, timeout=45) as response:
        if response.geturl() != url or response.headers.get_content_type() != "image/png":
            raise ValueError(f"The R2 cover URL did not return a PNG: {url}")
        data = response.read()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"The public R2 cover does not match the reviewed PNG: {url}")
        return data


def upload_cover(slug: str, data: bytes) -> str:
    digest = sha256(data).hexdigest()
    key = f"story-covers/{slug}.{digest}.png"
    url = f"{R2_ORIGIN}/{key}"
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.getenv("CLOUDFLARE_R2_API_TOKEN", "")
    credentials = "Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_R2_API_TOKEN for RGBKnights."
    if not token:
        try:
            verify_cover(url, digest)
        except HTTPError as error:
            if error.code != 404:
                raise
            error.close()
            raise ValueError(f"The approved cover has not been uploaded. {credentials}") from None
        return url

    if not re.fullmatch(r"[0-9a-f]{32}", account):
        raise ValueError(credentials)
    bucket = f"https://api.cloudflare.com/client/v4/accounts/{account}/r2/buckets/{R2_BUCKET}"
    try:
        domain = cloudflare(f"{bucket}/domains/custom/{R2_HOST}", token)
        if domain["domain"] != R2_HOST or not domain["enabled"]:
            raise ValueError(f"{R2_BUCKET} must serve {R2_HOST} before publishing a cover.")
        uploaded = cloudflare(f"{bucket}/objects/{key}", token, png=data)
        if uploaded["key"] != key:
            raise ValueError(f"Cloudflare returned a different object key for {url}.")
    except HTTPError as error:
        if error.code not in (401, 403):
            raise
        error.close()
        raise ValueError(f"Cloudflare denied R2 access for RGBKnights. {credentials}") from None
    verify_cover(url, digest)
    return url
