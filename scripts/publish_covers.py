"""Upload the built edition's approved covers to Cloudflare R2."""

import argparse
from hashlib import md5, sha256
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


CLOUDFLARE_ACCOUNTS = "https://api.cloudflare.com/client/v4/accounts"


def cloudflare(url: str, token: str, *, method: str = "GET", data: bytes | None = None,
               content_type: str = "application/json") -> dict:
    request = Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Content-Type": content_type,
    })
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    if not result["success"]:
        raise ValueError(f"Cloudflare R2 request failed: {result.get('errors', [])}")
    return result


def confirm_deployment_account(account_id: str, token: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{32}", account_id) or not token:
        raise ValueError("Set CLOUDFLARE_ACCOUNT_ID and the site's Cloudflare deployment token.")
    account_url = f"{CLOUDFLARE_ACCOUNTS}/{account_id}"
    account = cloudflare(account_url, token)["result"]
    hostname = "stories.rgbknights.com"
    domains = cloudflare(f"{account_url}/workers/domains?hostname={hostname}", token)["result"]
    if not any(domain["hostname"] == hostname and domain["service"] == "story-computing-machine-guide"
               for domain in domains):
        raise ValueError(f"The configured Cloudflare account does not own the Worker for {hostname}.")
    name = re.sub(r"[^\s@]+@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", r"…@\1", account["name"])
    print(f"Confirmed Cloudflare account {name!r} owns the Worker for {hostname}.", flush=True)


def object_hashes(bucket: str, token: str) -> dict[str, str]:
    objects = {}
    query = {"prefix": "story-covers/", "per_page": "1000"}
    while True:
        page = cloudflare(f"{bucket}/objects?{urlencode(query)}", token)
        objects.update({obj["key"]: obj["etag"].strip('"') for obj in page["result"]})
        pagination = page.get("result_info") or {}
        if not pagination.get("is_truncated"):
            return objects
        query["cursor"] = pagination["cursor"]


def publish(site: Path, bucket_name: str, account_id: str, token: str) -> tuple[int, int]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket_name):
        raise ValueError("Use a valid R2 bucket name.")
    if not re.fullmatch(r"[0-9a-f]{32}", account_id) or not token:
        raise ValueError("Set CLOUDFLARE_ACCOUNT_ID and a Cloudflare API token with R2 write access.")
    manifest = json.loads((site / "cover-objects.json").read_text(encoding="utf-8"))
    covers = {}
    for path, key in manifest.items():
        name = re.fullmatch(r"story-covers/([a-z0-9]+(?:-[a-z0-9]+)*)\.png", path)
        if not name:
            raise ValueError(f"Invalid cover path: {path}")
        source = site / path
        with source.open("rb") as image:
            digest = sha256(image.read()).hexdigest()
        if key != f"story-covers/{name[1]}/{digest}.png":
            raise ValueError(f"Cover bytes do not match the built edition: {path}")
        covers[key] = source

    buckets = f"{CLOUDFLARE_ACCOUNTS}/{account_id}/r2/buckets"
    bucket = f"{buckets}/{bucket_name}"
    try:
        stored = object_hashes(bucket, token)
    except HTTPError as error:
        if error.code != 404:
            raise
        error.close()
        cloudflare(buckets, token, method="POST", data=json.dumps({"name": bucket_name}).encode())
        stored = object_hashes(bucket, token)

    uploaded = 0
    for key, source in covers.items():
        data = source.read_bytes()
        if sha256(data).hexdigest() != Path(key).stem:
            raise ValueError(f"Cover changed during upload: {source}")
        checksum = md5(data, usedforsecurity=False).hexdigest()
        if stored.get(key) == checksum:
            continue
        response = cloudflare(f"{bucket}/objects/{key}", token, method="PUT", data=data,
                              content_type="image/png")["result"]
        if response["key"] != key or response["etag"].strip('"') != checksum:
            raise ValueError(f"R2 returned unexpected metadata for {key}")
        print(f"Uploaded {source.name} to {bucket_name}/{key}")
        uploaded += 1
    return uploaded, len(covers) - uploaded


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("bucket")
    args = parser.parse_args()
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    deployment_token = os.getenv("CLOUDFLARE_API_TOKEN", "")
    r2_token = os.getenv("CLOUDFLARE_R2_API_TOKEN") or deployment_token
    try:
        confirm_deployment_account(account_id, deployment_token)
        uploaded, present = publish(args.site, args.bucket, account_id, r2_token)
    except HTTPError as error:
        with error:
            try:
                detail = json.load(error).get("errors", [])
            except ValueError:
                detail = error.reason
        raise SystemExit(f"Cloudflare R2 returned HTTP {error.code}: {detail}") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(f"R2 covers: {uploaded} uploaded, {present} already present.")
