#!/bin/bash
# today-work 워커를 remin1994 Cloudflare 계정으로 올린다. 예: ./cf.sh deploy
cd "$(dirname "$0")"
export CLOUDFLARE_API_TOKEN=$(grep -E '^AREA_CF_API_TOKEN=' ~/.claude/.env | head -1 | cut -d= -f2- | tr -d '"'"'")
export CLOUDFLARE_ACCOUNT_ID=$(curl -s -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" https://api.cloudflare.com/client/v4/accounts | python3 -c "import json,sys;print(json.load(sys.stdin)['result'][0]['id'])")
exec npx -y wrangler@4 "$@"
