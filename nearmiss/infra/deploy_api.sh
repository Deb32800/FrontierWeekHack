#!/bin/bash
set -euo pipefail

# NearMiss engine API on Azure Functions (Flex Consumption). Reads and updates ../.env

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a; source "$ROOT/.env"; set +a

STORAGE="nearmissst$SUFFIX"
APP="nearmiss-engine-$SUFFIX"
INSIGHTS="nearmiss-insights-$SUFFIX"

if ! az functionapp show -g "$RESOURCE_GROUP" -n "$APP" --query name -o tsv >/dev/null 2>&1; then
    echo ">>> Storage account $STORAGE"
    az storage account create -n "$STORAGE" -g "$RESOURCE_GROUP" -l "$LOCATION" --sku Standard_LRS \
        --allow-blob-public-access false --output none
    echo ">>> Function app $APP"
    az functionapp create -g "$RESOURCE_GROUP" -n "$APP" --storage-account "$STORAGE" \
        --flexconsumption-location "$LOCATION" --runtime python --runtime-version 3.12 \
        --app-insights "$INSIGHTS" --output none
fi

CONN=$(az storage account show-connection-string -n "$STORAGE" -g "$RESOURCE_GROUP" --query connectionString -o tsv)
az functionapp config appsettings set -g "$RESOURCE_GROUP" -n "$APP" \
    --settings "NEARMISS_STATE_CONNECTION=$CONN" "NEARMISS_ANONYMOUS=${NEARMISS_ANONYMOUS:-0}" --output none
grep -q '^NEARMISS_FUNCTION_APP=' "$ROOT/.env" || echo "NEARMISS_FUNCTION_APP=$APP" >> "$ROOT/.env"

echo ">>> Identity for running the Foundry agents"
PRINCIPAL=$(az functionapp identity assign -g "$RESOURCE_GROUP" -n "$APP" --query principalId -o tsv)
FOUNDRY_ID=$(az cognitiveservices account show -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" --query id -o tsv)
az role assignment create --assignee-object-id "$PRINCIPAL" --assignee-principal-type ServicePrincipal \
    --role "Foundry User" --scope "$FOUNDRY_ID" --output none 2>/dev/null || true

echo ">>> Site code, manager codes, speech key"
"$ROOT/.venv/bin/python" "$ROOT/infra/configure_app.py"

# One instance serves several requests at once: a website request runs agents whose tools call back into this app.
az functionapp scale config set -g "$RESOURCE_GROUP" -n "$APP" --trigger-type http \
    --trigger-settings perInstanceConcurrency=16 --output none

echo ">>> Packaging"
BUILD="$ROOT/.build/api"
rm -rf "$ROOT/.build"; mkdir -p "$BUILD/data/replays"
cp "$ROOT"/api/*.py "$ROOT"/api/host.json "$ROOT"/api/requirements.txt "$BUILD/"
mkdir -p "$BUILD/web" && cp "$ROOT"/api/web/*.html "$BUILD/web/"
cp "$ROOT"/engine.py "$ROOT"/store.py "$ROOT"/service.py "$BUILD/"
cp "$ROOT"/data/*.json "$BUILD/data/"
cp "$ROOT"/data/replays/*.json "$BUILD/data/replays/"
(cd "$BUILD" && zip -qr ../api.zip .)

echo ">>> Deploying"
az functionapp deployment source config-zip -g "$RESOURCE_GROUP" -n "$APP" --src "$ROOT/.build/api.zip" \
    --build-remote true --output none

HOST=$(az functionapp show -g "$RESOURCE_GROUP" -n "$APP" --query "properties.defaultHostName" -o tsv)
[ -n "$HOST" ] || HOST="$APP.azurewebsites.net"
KEY=$(az functionapp keys list -g "$RESOURCE_GROUP" -n "$APP" --query "functionKeys.default" -o tsv)

grep -v -E '^(NEARMISS_API_URL|NEARMISS_API_KEY|NEARMISS_FUNCTION_APP)=' "$ROOT/.env" > "$ROOT/.env.tmp"
{
    cat "$ROOT/.env.tmp"
    echo "NEARMISS_FUNCTION_APP=$APP"
    echo "NEARMISS_API_URL=https://$HOST/api"
    echo "NEARMISS_API_KEY=$KEY"
} > "$ROOT/.env"
rm -f "$ROOT/.env.tmp"
echo "Done. API: https://$HOST/api"
