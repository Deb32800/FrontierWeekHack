#!/bin/bash
set -euo pipefail

# NearMiss infrastructure: resource group, Foundry account + project, three model deployments,
# Log Analytics, Application Insights. Writes ../.env

az config set extension.use_dynamic_install=yes_without_prompt --only-show-errors >/dev/null 2>&1 || true
az extension add --name application-insights --only-show-errors >/dev/null 2>&1 || true

SUFFIX="${SUFFIX:-$(openssl rand -hex 4)}"
RESOURCE_GROUP="${RESOURCE_GROUP:-nearmiss-rg-$SUFFIX}"
LOCATION="${LOCATION:-swedencentral}"
FOUNDRY_RESOURCE_NAME="${FOUNDRY_RESOURCE_NAME:-nearmiss-$SUFFIX}"
PROJECT_NAME="${PROJECT_NAME:-nearmiss-project}"
MODEL_DEPLOYMENT_NAME="${MODEL_DEPLOYMENT_NAME:-gpt-5.4}"
MODEL_VERSION="${MODEL_VERSION:-2026-03-05}"
MODEL_SKU="${MODEL_SKU:-DataZoneStandard}"
MODEL_CAPACITY="${MODEL_CAPACITY:-80}"
MINI_DEPLOYMENT_NAME="${MINI_DEPLOYMENT_NAME:-gpt-5.4-mini}"
MINI_CAPACITY="${MINI_CAPACITY:-200}"
EMBEDDING_DEPLOYMENT_NAME="${EMBEDDING_DEPLOYMENT_NAME:-text-embedding-3-small}"
LOG_ANALYTICS_NAME="nearmiss-logs-$SUFFIX"
APP_INSIGHTS_NAME="nearmiss-insights-$SUFFIX"
SUBSCRIPTION_ID=$(az account show --query id -o tsv)

echo "Resource group:  $RESOURCE_GROUP ($LOCATION)"
echo "Foundry account: $FOUNDRY_RESOURCE_NAME / $PROJECT_NAME"

echo ">>> Resource group"
az group create --name "$RESOURCE_GROUP" --location "$LOCATION" --tags project=nearmiss environment=hack --output none

echo ">>> Foundry account"
az rest --method PUT \
    --url "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.CognitiveServices/accounts/$FOUNDRY_RESOURCE_NAME?api-version=2026-03-01" \
    --body "{\"kind\": \"AIServices\", \"sku\": {\"name\": \"S0\"}, \"location\": \"$LOCATION\", \"identity\": {\"type\": \"SystemAssigned\"}, \"properties\": {\"customSubDomainName\": \"$FOUNDRY_RESOURCE_NAME\", \"publicNetworkAccess\": \"Enabled\", \"allowProjectManagement\": true}}" \
    --output none

for i in $(seq 1 36); do
    STATE=$(az cognitiveservices account show -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" --query "properties.provisioningState" -o tsv 2>/dev/null || echo "Pending")
    [ "$STATE" = "Succeeded" ] && break
    [ "$STATE" = "Failed" ] && { echo "Foundry account provisioning failed"; exit 1; }
    echo "    state: $STATE ($i/36)"; sleep 10
done

FOUNDRY_RESOURCE_ID=$(az cognitiveservices account show -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" --query id -o tsv)
az resource update --ids "$FOUNDRY_RESOURCE_ID" --set properties.disableLocalAuth=false --output none || true

echo ">>> Foundry project"
az cognitiveservices account project create -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" \
    --project-name "$PROJECT_NAME" --location "$LOCATION" --output none

deploy_model() {
    echo ">>> Model $1 ($2, $4 x $5)"
    az cognitiveservices account deployment create -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" \
        --deployment-name "$1" --model-name "$1" --model-version "$2" --model-format OpenAI \
        --sku-name "$4" --sku-capacity "$5" --output none
}
latest() {
    az cognitiveservices account list-models -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" \
        --query "[?name=='$1'].version | sort(@) | [-1]" -o tsv
}
deploy_model "$MODEL_DEPLOYMENT_NAME" "$MODEL_VERSION" x "$MODEL_SKU" "$MODEL_CAPACITY"
deploy_model "$MINI_DEPLOYMENT_NAME" "$(latest "$MINI_DEPLOYMENT_NAME")" x GlobalStandard "$MINI_CAPACITY"
deploy_model "$EMBEDDING_DEPLOYMENT_NAME" "$(latest "$EMBEDDING_DEPLOYMENT_NAME")" x GlobalStandard 100

echo ">>> Log Analytics and Application Insights"
az monitor log-analytics workspace create -g "$RESOURCE_GROUP" --workspace-name "$LOG_ANALYTICS_NAME" --location "$LOCATION" --output none
LOG_ANALYTICS_ID=$(az monitor log-analytics workspace show -g "$RESOURCE_GROUP" --workspace-name "$LOG_ANALYTICS_NAME" --query id -o tsv)
az monitor app-insights component create --app "$APP_INSIGHTS_NAME" -g "$RESOURCE_GROUP" --location "$LOCATION" --workspace "$LOG_ANALYTICS_ID" --output none
APP_INSIGHTS_CONN_STRING=$(az monitor app-insights component show --app "$APP_INSIGHTS_NAME" -g "$RESOURCE_GROUP" --query connectionString -o tsv)
APP_INSIGHTS_RESOURCE_ID=$(az monitor app-insights component show --app "$APP_INSIGHTS_NAME" -g "$RESOURCE_GROUP" --query id -o tsv)

echo ">>> Connecting Application Insights to the Foundry account"
az rest --method PUT \
    --url "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.CognitiveServices/accounts/$FOUNDRY_RESOURCE_NAME/connections/appinsights-conn?api-version=2025-06-01" \
    --body "{\"properties\": {\"category\": \"AppInsights\", \"target\": \"$APP_INSIGHTS_RESOURCE_ID\", \"authType\": \"ApiKey\", \"credentials\": {\"key\": \"$APP_INSIGHTS_CONN_STRING\"}, \"isSharedToAll\": true, \"metadata\": {\"ApiType\": \"Azure\", \"ResourceId\": \"$APP_INSIGHTS_RESOURCE_ID\"}}}" \
    --output none || echo "    could not link Application Insights automatically; connect it in the Foundry portal"

FOUNDRY_ENDPOINT=$(az cognitiveservices account show -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" --query "properties.endpoint" -o tsv)
PROJECT_ENDPOINT=$(az cognitiveservices account project show -n "$FOUNDRY_RESOURCE_NAME" -g "$RESOURCE_GROUP" --project-name "$PROJECT_NAME" --query "properties.endpoints.\"AI Foundry API\"" -o tsv)

ENV_FILE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.env"
cat > "$ENV_FILE" << EOF
SUFFIX=$SUFFIX
AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID
RESOURCE_GROUP=$RESOURCE_GROUP
LOCATION=$LOCATION
FOUNDRY_RESOURCE_NAME=$FOUNDRY_RESOURCE_NAME
PROJECT_NAME=$PROJECT_NAME
FOUNDRY_ENDPOINT=$FOUNDRY_ENDPOINT
PROJECT_ENDPOINT=$PROJECT_ENDPOINT
MODEL_DEPLOYMENT_NAME=$MODEL_DEPLOYMENT_NAME
MINI_DEPLOYMENT_NAME=$MINI_DEPLOYMENT_NAME
EMBEDDING_DEPLOYMENT_NAME=$EMBEDDING_DEPLOYMENT_NAME
APPLICATIONINSIGHTS_CONNECTION_STRING=$APP_INSIGHTS_CONN_STRING
AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING=true
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true
EOF
echo "Done. Settings written to $ENV_FILE"
