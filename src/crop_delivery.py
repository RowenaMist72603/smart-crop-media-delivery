"""Smart-crop delivery workflow for creator media."""

from __future__ import annotations

import json
import uuid
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class CropRequest:
    image: str
    aspect: str


@dataclass(frozen=True)
class Variant:
    name: str
    aspect: str


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 3:
                    delay = error.headers.get("Retry-After")
                    time.sleep(float(delay) if delay else 2**attempt)
                    continue
                if status >= 500:
                    raise InfraiError("HTTP_ERROR", {"status": status}, status) from error
            except URLError as error:
                raise InfraiError("TRANSPORT_ERROR", {"reason": str(error.reason)}, 0) from error
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise InfraiError("RATE_LIMITED", {"status": 429}, 429)

    def ensure_bucket(self, bucket: str) -> dict[str, Any]:
        return self.request("POST", "/v1/storage/bucket/create", {"name": bucket})

    def upload(self, image: str, filename: str) -> dict[str, Any]:
        return self.request("POST", "/v1/image/upload", {"file": image, "filename": filename})

    def smart_crop(self, request: CropRequest) -> dict[str, Any]:
        return self.request("POST", "/v1/image/smart_crop", {"image": request.image, "aspect": request.aspect})

    def store_crop(self, bucket: str, key: str, crop: dict[str, Any]) -> None:
        with urlopen(crop["url"], timeout=30) as response:
            content = response.read()
            content_type = response.headers.get("Content-Type", "application/octet-stream")
        path = f"/v1/storage/object/presign/{quote(bucket, safe='')}/{quote(key, safe='/')}"
        signed = self.request("POST", path, {"op": "put", "content_type": content_type})["data"]
        headers = dict(signed.get("headers") or {})
        headers.setdefault("Content-Type", content_type)
        with urlopen(Request(signed["url"], data=content, headers=headers, method="PUT"), timeout=30) as response:
            response.read()

    def presign_get(self, bucket: str, key: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/storage/object/presign/{quote(bucket, safe='')}/{quote(key, safe='/')}", {"op": "get"})

def choose_variants(source_width: int, source_height: int) -> list[Variant]:
    """Keep portrait crops only when the source can support their height."""
    variants = [Variant("social-square", "1:1"), Variant("feed-landscape", "4:3")]
    if source_height >= source_width:
        variants.append(Variant("story-portrait", "9:16"))
    return variants


def deliver_image(client: InfraiClient, image: str, filename: str, bucket: str, width: int, height: int) -> list[dict[str, Any]]:
    client.ensure_bucket(bucket)
    uploaded = client.upload(image, filename)
    source = uploaded["data"]
    results = []
    for variant in choose_variants(width, height):
        cropped = client.smart_crop(CropRequest(source, variant.aspect))
        crop_data = cropped["data"]
        key = f"{uuid.uuid4().hex}/{variant.name}"
        client.store_crop(bucket, key, crop_data)
        download = client.presign_get(bucket, key)
        results.append({"name": variant.name, "aspect": variant.aspect, "image": crop_data, "download": download["data"]})
    return results
