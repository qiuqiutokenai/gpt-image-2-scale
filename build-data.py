#!/usr/bin/env python3

import json
import math
import re
import struct
import sys
from datetime import datetime
from pathlib import Path


def image_info(path: Path):
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        width, height = struct.unpack(">II", data[16:24])
        return "PNG", width, height

    if data.startswith(b"\xff\xd8"):
        index = 2
        while index + 9 < len(data):
            if data[index] != 0xFF:
                index += 1
                continue
            marker = data[index + 1]
            index += 2
            if marker in (0xD8, 0xD9):
                continue
            length = struct.unpack(">H", data[index:index + 2])[0]
            if marker in range(0xC0, 0xC4):
                height, width = struct.unpack(">HH", data[index + 3:index + 7])
                return "JPEG", width, height
            index += length

    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X":
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            return "WEBP", width, height

    raise ValueError("Unsupported or invalid image format")


def expected_data(model):
    ratio_match = re.search(r"-(\d+)x(\d+)$", model)
    tier_match = re.search(r"-(1k|2k|4k)-", model)
    ratio = f"{ratio_match.group(1)}:{ratio_match.group(2)}" if ratio_match else "-"
    tier = tier_match.group(1).upper() if tier_match else "-"
    return tier, ratio


def ratio_of(width, height):
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def ratio_matches(width, height, expected_ratio):
    try:
        expected_width, expected_height = (int(value) for value in expected_ratio.split(":"))
        return width * expected_height == height * expected_width
    except (ValueError, AttributeError):
        return False


def main(meta_dir_name, output_name):
    meta_dir = Path(meta_dir_name)
    base_dir = meta_dir.parent
    results = []

    for meta_path in meta_dir.glob("*.json"):
        item = json.loads(meta_path.read_text(encoding="utf-8"))
        tier, expected_ratio = expected_data(item["model"])
        item["tier"] = tier
        item["expected_ratio"] = expected_ratio
        item["format"] = None
        item["width"] = None
        item["height"] = None
        item["actual_ratio"] = None
        item["file_bytes"] = None

        if item["success"] and item.get("asset"):
            image_path = base_dir / item["asset"]
            try:
                image_format, width, height = image_info(image_path)
                item["format"] = image_format
                item["width"] = width
                item["height"] = height
                item["actual_ratio"] = ratio_of(width, height)
                item["file_bytes"] = image_path.stat().st_size
                item["ratio_matches"] = ratio_matches(width, height, item["expected_ratio"])
                item["display_ratio"] = item["expected_ratio"] if item["ratio_matches"] else item["actual_ratio"]
            except Exception as exc:
                item["success"] = False
                item["error"] = f"Image inspection failed: {exc}"
        results.append(item)

    ratio_order = ["16:9", "1:1", "21:9", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16"]
    tier_order = {"1K": 0, "2K": 1, "4K": 2}
    results.sort(key=lambda item: (
        tier_order.get(item["tier"], 9),
        ratio_order.index(item["expected_ratio"]) if item["expected_ratio"] in ratio_order else 99,
        item["model"],
    ))

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total": len(results),
        "success": sum(1 for item in results if item["success"]),
        "failed": sum(1 for item in results if not item["success"]),
        "results": results,
    }
    output = "window.MODEL_VALIDATION_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n"
    Path(output_name).write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
