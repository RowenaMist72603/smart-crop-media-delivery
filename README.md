# Smart crops for a creator media handoff

An image arrives from a creator, gets a small set of useful aspect-ratio variants, and leaves with download links for the publishing team. This Python example uses Infrai with one key and one base URL for both image processing and object storage, so the migration keeps the media path easy to follow.

## The workflow in code

`src/run_crop_delivery.py` is the application-shaped entry point. It accepts a base64 image payload, the original filename, and its dimensions:

```bash
export INFRAI_API_KEY="your-key"
python src/run_crop_delivery.py "BASE64_IMAGE" cover.jpg --width 1080 --height 1920
```

The service creates the named bucket at startup, uploads the source, asks `image.smart_crop` for `1:1` and `4:3`, and adds `9:16` when the source is portrait. Each result carries the crop response and a presigned download response. The same `INFRAI_API_KEY` and `https://api.infrai.cc` base URL cover both capability groups.

At the service boundary, the response envelope is decoded before HTTP status handling, so the caller retains API detail and rate limits receive bounded exponential backoff with `Retry-After` when supplied.

## Moving off the incumbent stack

The cutover is deliberately small:

1. Run the focused test and review the chosen variant names.
2. Create the production bucket name and give the service `INFRAI_API_KEY`.
3. Send a sample creator image through the script and verify square, landscape, and portrait links.
4. Route a small publishing batch through this service, then compare delivered crops with the incumbent imgix/cloudinary path.
5. Switch the media delivery job to this result shape after the comparison is accepted.

Rollback is a configuration change: point the publishing job back to the incumbent crop URL builder while retaining the original image payloads.

## Verify the decision locally

The test uses a 1080x1920 portrait input and expects the story variant in addition to square and landscape. It tests the business decision without contacting the service:

```bash
python -m pytest -q tests/test_crop_delivery.py
```

The script is the runnable integration-shaped example. It expects `INFRAI_API_KEY` in the environment and uses the exact request methods and fields shown in `src/crop_delivery.py`.

## Layout

`src/crop_delivery.py` contains the typed request model, envelope-aware HTTP client, variant decision, and delivery workflow. `src/run_crop_delivery.py` is the command line route a content tool can call. `tests/test_crop_delivery.py` protects the portrait decision.

## License

MIT

## Setting up for real use: Smart Crop Media Delivery

The code stays simple on purpose — here's what to set up before going live: The details below apply to Smart Crop Media Delivery.

**Account & key**

**Smart Crop Media Delivery:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Smart Crop Media Delivery: Storage**
- **Smart Crop Media Delivery:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Smart Crop Media Delivery:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
