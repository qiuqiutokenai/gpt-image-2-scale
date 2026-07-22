#!/usr/bin/env python3

import base64
import importlib.util
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
TMP_DIR = Path("/tmp/qiuqiu-image-validation")
ASSET_DIR = BASE_DIR / "assets"
META_DIR = BASE_DIR / ".meta"
PROMPT = "一只橙色小猫坐在窗边，柔和阳光，简洁插画风格"
ENDPOINT = "https://qiuqiutoken.com/v1/images/generations"

BUILD_DATA_SPEC = importlib.util.spec_from_file_location("build_data", BASE_DIR / "build-data.py")
BUILD_DATA_MODULE = importlib.util.module_from_spec(BUILD_DATA_SPEC)
BUILD_DATA_SPEC.loader.exec_module(BUILD_DATA_MODULE)


def read_metrics(path):
    if not path.exists():
        return 0, 0.0
    parts = path.read_text(encoding="utf-8").strip().split()
    try:
        status = int(parts[0])
    except (IndexError, ValueError):
        status = 0
    try:
        duration = float(parts[1])
    except (IndexError, ValueError):
        duration = 0.0
    return status, duration


def main():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)
    models = [line.strip() for line in (BASE_DIR / "models.txt").read_text().splitlines() if line.strip()]

    for model in models:
        response_path = TMP_DIR / f"{model}.response.json"
        metrics_path = TMP_DIR / f"{model}.metrics"
        asset_path = ASSET_DIR / f"{model}.png"
        status, duration = read_metrics(metrics_path)
        success = False
        error = None

        try:
            response = json.loads(response_path.read_text(encoding="utf-8"))
            encoded = response.get("data", [{}])[0].get("b64_json")
            if status == 200 and encoded:
                asset_path.write_bytes(base64.b64decode(encoded))
                success = True
            else:
                api_error = response.get("error")
                if isinstance(api_error, dict):
                    error = api_error.get("message")
                elif api_error:
                    error = str(api_error)
                error = error or response.get("message") or "No Base64 image returned"
        except Exception as exc:
            error = f"Unable to process API response: {exc}"

        meta = {
            "model": model,
            "prompt": PROMPT,
            "endpoint": ENDPOINT,
            "method": "POST",
            "request": {"model": model, "prompt": PROMPT, "n": 1},
            "http_status": status,
            "duration_seconds": duration,
            "attempts": 1,
            "success": success,
            "error": error,
            "asset": f"assets/{model}.png" if success else None,
        }
        (META_DIR / f"{model}.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    BUILD_DATA_MODULE.main(str(META_DIR), str(BASE_DIR / "data.js"))


if __name__ == "__main__":
    main()
