#!/usr/bin/env bash
# Deploy Aura TTS API to Render once a repo and an API key exist.
#   RENDER_API_KEY=... REPO_URL=https://github.com/<user>/aura-tts-api bash deploy_render.sh
set -euo pipefail
: "${RENDER_API_KEY:?set RENDER_API_KEY}"
: "${REPO_URL:?set REPO_URL (public git repo containing this folder)}"
OWNER_ID="${RENDER_OWNER_ID:-}"
curl -sS -X POST https://api.render.com/v1/services \
  -H "Authorization: Bearer $RENDER_API_KEY" -H 'Content-Type: application/json' \
  -d "{\"type\":\"web_service\",\"name\":\"aura-tts-api\",\"ownerId\":\"$OWNER_ID\",\"repo\":\"$REPO_URL\",\"branch\":\"main\",\"autoDeploy\":\"yes\",\"envVars\":[{\"key\":\"MAX_CHARS\",\"value\":\"400\"},{\"key\":\"WARM_ON_START\",\"value\":\"1\"}],\"serviceDetails\":{\"env\":\"docker\",\"plan\":\"free\",\"region\":\"frankfurt\",\"healthCheckPath\":\"/health\"}}" | head -c 800
