#!/usr/bin/env python3
"""Send measured video dimensions to Chazon's n8n review gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from reel_geometry import displayed_ratio


def measure(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
         "stream=width,height,sample_aspect_ratio:stream_side_data=rotation:stream_tags=rotate",
         "-of", "json", str(path.resolve())],
        check=True, capture_output=True, text=True, timeout=20,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise ValueError("no video stream found")
    video = streams[0]
    display_ratio, rotation = displayed_ratio(video)
    return {"filename": path.name, "width": video["width"], "height": video["height"],
            "aspectRatio": f"{display_ratio.numerator}:{display_ratio.denominator}",
            "rotation": rotation}


def check_gate(endpoint: str, video: dict) -> dict:
    aspect_ratio = video["aspectRatio"]
    request = Request(endpoint, data=json.dumps({"aspectRatio": aspect_ratio}).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=10) as response:
            status, body = response.status, json.load(response)
    except HTTPError as error:
        if error.code != 422:
            raise
        with error:
            status, body = error.code, json.load(error)
    expected = (200, "review") if aspect_ratio == "9:16" else (422, "re_export")
    if (not isinstance(body, dict) or (status, body.get("route")) != expected
            or body.get("aspectRatio") != aspect_ratio):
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
