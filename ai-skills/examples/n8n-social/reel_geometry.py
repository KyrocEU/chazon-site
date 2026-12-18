"""Compute playback geometry from a video stream reported by ffprobe."""

from fractions import Fraction


def displayed_ratio(stream: dict) -> tuple[Fraction, int]:
    width, height = stream.get("width", 0), stream.get("height", 0)
    if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
        raise ValueError("video dimensions must be positive integers")
    aspect = stream.get("sample_aspect_ratio")
    pixel_ratio = Fraction(aspect.replace(":", "/")) if aspect not in (None, "N/A", "0:1") else Fraction(1)
    if pixel_ratio <= 0:
        raise ValueError("video pixel aspect ratio must be positive")
    tagged_rotation = (stream.get("tags") or {}).get("rotate", 0)
    rotation = Fraction(str(next((item["rotation"] for item in (stream.get("side_data_list") or [])
                                  if "rotation" in item), tagged_rotation)))
    if rotation % 90:
        raise ValueError("video metadata must use right-angle rotation")
    display = Fraction(width, height) * pixel_ratio
    return (1 / display if rotation % 180 else display), int(rotation)
