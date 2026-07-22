#!/bin/bash

set -uo pipefail

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
ASSET_DIR="$BASE_DIR/assets"
META_DIR="$BASE_DIR/.meta"
RUN_TMP="/tmp/qiuqiu-image-validation"
API_BASE="https://qiuqiutoken.com"
PROMPT_TEXT="一只橙色小猫坐在窗边，柔和阳光，简洁插画风格"
CONCURRENCY="${QIUQIU_CONCURRENCY:-8}"

mkdir -p "$ASSET_DIR" "$META_DIR" "$RUN_TMP"

if [[ "${1:-}" == "--worker" ]]; then
  model="${2:?missing model id}"
  payload_file="$RUN_TMP/$model.request.json"
  response_file="$RUN_TMP/$model.response.json"
  asset_file="$ASSET_DIR/$model.png"
  meta_file="$META_DIR/$model.json"

  jq -cn \
    --arg model "$model" \
    --arg prompt "$PROMPT_TEXT" \
    '{model: $model, prompt: $prompt, n: 1}' > "$payload_file"

  http_status="000"
  duration="0"
  attempt="0"
  success="false"

  for attempt in 1 2 3; do
    metrics="$(curl -sS --connect-timeout 20 --max-time 360 \
      -H "Authorization: Bearer $QIUQIU_TOKEN" \
      -H 'Content-Type: application/json' \
      --data-binary "@$payload_file" \
      -o "$response_file" \
      -w '%{http_code} %{time_total}' \
      "$API_BASE/v1/images/generations" 2>/dev/null || true)"

    http_status="${metrics%% *}"
    duration="${metrics#* }"
    [[ -n "$http_status" ]] || http_status="000"
    [[ -n "$duration" && "$duration" != "$metrics" ]] || duration="0"

    if [[ "$http_status" == "200" ]] && jq -e '.data[0].b64_json | type == "string" and length > 0' "$response_file" >/dev/null 2>&1; then
      jq -r '.data[0].b64_json' "$response_file" | base64 --decode > "$asset_file"
      success="true"
      break
    fi

    sleep $((attempt * 2))
  done

  error_message=""
  if [[ -f "$response_file" ]]; then
    error_message="$(jq -r '.error.message // .message // empty' "$response_file" 2>/dev/null || true)"
  fi
  if [[ "$success" != "true" && -z "$error_message" ]]; then
    error_message="Image generation failed or no Base64 image was returned"
  fi

  jq -n \
    --arg model "$model" \
    --arg prompt "$PROMPT_TEXT" \
    --arg endpoint "$API_BASE/v1/images/generations" \
    --arg http_status "$http_status" \
    --arg duration "$duration" \
    --arg error "$error_message" \
    --argjson attempts "$attempt" \
    --argjson success "$success" \
    '{
      model: $model,
      prompt: $prompt,
      endpoint: $endpoint,
      method: "POST",
      request: {model: $model, prompt: $prompt, n: 1},
      http_status: ($http_status | tonumber? // 0),
      duration_seconds: ($duration | tonumber? // 0),
      attempts: $attempts,
      success: $success,
      error: (if $error == "" then null else $error end),
      asset: (if $success then ("assets/" + $model + ".png") else null end)
    }' > "$meta_file"

  if [[ "$success" == "true" ]]; then
    echo "OK   $model  ${duration}s"
  else
    echo "FAIL $model  HTTP $http_status  $error_message"
  fi
  exit 0
fi

if [[ -z "${QIUQIU_TOKEN:-}" ]]; then
  echo "QIUQIU_TOKEN is required" >&2
  exit 1
fi

models_response="$RUN_TMP/models.json"
models_list="$RUN_TMP/models.txt"

curl -sS --connect-timeout 20 --max-time 60 \
  -H "Authorization: Bearer $QIUQIU_TOKEN" \
  -H 'Accept: application/json' \
  "$API_BASE/v1/models" > "$models_response"

jq -r '.data[] | select(.id | startswith("firefly-gpt-image-")) | .id' "$models_response" > "$models_list"

model_count="$(wc -l < "$models_list" | tr -d ' ')"
echo "Starting $model_count models with concurrency $CONCURRENCY"

xargs -P "$CONCURRENCY" -n 1 "$BASE_DIR/run-validation.sh" --worker < "$models_list"

python3 "$BASE_DIR/build-data.py" "$META_DIR" "$BASE_DIR/data.js"
echo "Completed. Report data written to $BASE_DIR/data.js"
