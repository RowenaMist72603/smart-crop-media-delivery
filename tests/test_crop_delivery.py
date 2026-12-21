from src.crop_delivery import InfraiClient, choose_variants, deliver_image


def test_portrait_source_gets_story_variant_for_creator_delivery() -> None:
    variants = choose_variants(1080, 1920)
    assert [(item.name, item.aspect) for item in variants] == [
        ("social-square", "1:1"),
        ("feed-landscape", "4:3"),
        ("story-portrait", "9:16"),
    ]


def test_delivery_uses_upload_url_as_crop_source() -> None:
    class FakeClient(InfraiClient):
        def __init__(self) -> None:
            self.sources = []
            self.stored = {}

        def ensure_bucket(self, bucket: str) -> dict:
            return {}

        def upload(self, image: str, filename: str) -> dict:
            return {"data": {"image_id": "pim_uploaded"}}

        def smart_crop(self, request):
            self.sources.append(request.image)
            return {"data": {"url": "cropped"}}

        def store_crop(self, bucket: str, key: str, crop: dict) -> None:
            self.stored[(bucket, key)] = crop

        def presign_get(self, bucket: str, key: str) -> dict:
            assert self.stored[(bucket, key)] == {"url": "cropped"}
            return {"data": {"url": "signed"}}

    client = FakeClient()
    deliver_image(client, "source", "cover.png", "bucket", 2, 1)

    assert client.sources == [
        {"image_id": "pim_uploaded"},
        {"image_id": "pim_uploaded"},
    ]


def test_store_crop_uploads_bytes_to_presigned_put(monkeypatch) -> None:
    import io
    from src import crop_delivery

    calls = []

    class Response(io.BytesIO):
        headers = {"Content-Type": "image/png"}

    def open_url(request, timeout):
        calls.append(request)
        return Response(b"crop-bytes" if isinstance(request, str) else b"")

    class Client(InfraiClient):
        def __init__(self):
            pass

        def request(self, method, path, body=None):
            assert method == "POST"
            assert path == "/v1/storage/object/presign/bucket/variant"
            assert body == {"op": "put", "content_type": "image/png"}
            return {"data": {"url": "https://storage.example/upload"}}

    monkeypatch.setattr(crop_delivery, "urlopen", open_url)
    Client().store_crop("bucket", "variant", {"url": "https://images.example/crop"})
    assert calls[0] == "https://images.example/crop"
    assert calls[1].get_method() == "PUT"
    assert calls[1].data == b"crop-bytes"
    assert calls[1].get_header("Content-type") == "image/png"
