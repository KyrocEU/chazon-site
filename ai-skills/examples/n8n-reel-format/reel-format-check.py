#!/usr/bin/env python3
"""Send measured video dimensions to Chazon's n8n review gate."""

from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def measure(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
         "stream=width,height,sample_aspect_ratio:stream_side_data=rotation",
         "-of", "json", str(path.resolve())],
        check=True, capture_output=True, text=True, timeout=20,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise ValueError("no video stream found")
    video = streams[0]
    width, height = video["width"], video["height"]
    pixels = video.get("sample_aspect_ratio")
    sample_ratio = Fraction(pixels.replace(":", "/")) if pixels not in (None, "N/A", "0:1") else Fraction(1)
    if width <= 0 or height <= 0 or sample_ratio <= 0:
        raise ValueError("video dimensions and sample aspect ratio must be positive")
    display_ratio = Fraction(width, height) * sample_ratio
    rotation = next((item["rotation"] for item in video.get("side_data_list", [])
                     if "rotation" in item), 0)
    if rotation % 90:
        raise ValueError("video metadata must use right-angle rotation")
    if rotation % 180:
        display_ratio = 1 / display_ratio
    return {"filename": path.name, "width": width, "height": height,
            "aspectRatio": f"{display_ratio.numerator}:{display_ratio.denominator}",
            "rotation": rotation}


def check_gate(endpoint: str, video: dict) -> dict:
    request = Request(endpoint, data=json.dumps(video).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=10) as response:
            status, body = response.status, json.load(response)
    except HTTPError as error:
        if error.code != 422:
            raise
        with error:
            status, body = error.code, json.load(error)
    expected = (200, "review") if video["aspectRatio"] == "9:16" else (422, "re_export")
    if (not isinstance(body, dict) or (status, body.get("route")) != expected
            or body.get("aspectRatio") != video["aspectRatio"]):
        raise ValueError("workflow response does not match the measured video format")
    return {**video, "httpStatus": status, "route": body["route"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--webhook", required=True)
    args = parser.parse_args()
    try:
        receipt = check_gate(args.webhook, measure(args.video))
    except (ArithmeticError, KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as error:
        print(f"Reel format check failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, ensure_ascii=False))
    return 0 if receipt["route"] == "review" else 2


if __name__ == "__main__":
    sys.exit(main())
