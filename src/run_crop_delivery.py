import argparse
import json

from crop_delivery import InfraiClient, deliver_image


def main() -> None:
    parser = argparse.ArgumentParser(description="Create creator-ready smart-crop variants")
    parser.add_argument("image", help="base64 image payload")
    parser.add_argument("filename")
    parser.add_argument("--bucket", default="creator-media")
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    args = parser.parse_args()
    result = deliver_image(InfraiClient(), args.image, args.filename, args.bucket, args.width, args.height)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
