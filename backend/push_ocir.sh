#!/bin/bash
set -euo pipefail

# Required env vars (fill values before running)
export DB_BACKEND="adb"
export ADB_USER="YOUR_ADB_USER"
export ADB_PASSWORD="YOUR_ADB_PASSWORD"
export ADB_DSN="YOUR_ADB_DSN"
export ADB_VECTOR_DIM="1536"
export ADB_WALLET_PASSWORD="YOUR_ADB_WALLET_PASSWORD"
export ADB_WALLET_DIR="/app/wallet"
WALLET_ZIP_PATH="/path/to/Wallet.zip"
export ADB_WALLET_ZIP_B64="$(base64 -i "${WALLET_ZIP_PATH}" | tr -d '\n')"

export OCI_GENAI_ENDPOINT="https://inference.generativeai.YOUR_REGION.oci.oraclecloud.com"
export OCI_GENAI_MGMT_ENDPOINT="https://generativeai.YOUR_REGION.oci.oraclecloud.com"
export OCI_COMPARTMENT_ID="ocid1.compartment.oc1..YOUR_COMPARTMENT_OCID"
export OCI_MODEL_ID="ocid1.generativeaimodel.oc1.YOUR_REGION.YOUR_MODEL_OCID"
export OCI_EMBEDDING_MODEL_ID="ocid1.generativeaimodel.oc1.YOUR_REGION.YOUR_EMBEDDING_MODEL_OCID"

export ADMIN_USER="YOUR_ADMIN_USER"
export ADMIN_PASS="YOUR_ADMIN_PASS"

 

REGION="iad"
NAMESPACE="idrvpjvdnx7h"
REPO="digital_twin_repo"
IMAGE_TAG="latest"

IMAGE="${REGION}.ocir.io/${NAMESPACE}/${REPO}:${IMAGE_TAG}"

echo "Logging into OCIR: ${REGION}.ocir.io"
docker login "${REGION}.ocir.io"

echo "Building image: ${IMAGE}"
docker build -t "${IMAGE}" "$(dirname "$0")"

echo "Pushing image: ${IMAGE}"
docker push "${IMAGE}"

echo "Creating Container Instance..."

COMPARTMENT_ID="ocid1.compartment.oc1..YOUR_COMPARTMENT_OCID"
SUBNET_ID="ocid1.subnet.oc1.YOUR_SUBNET_OCID"
DISPLAY_NAME="container_instance_digital_twin"
AVAILABILITY_DOMAIN="YOUR_AD_NAME"

SHAPE="CI.Standard.A1.Flex"
OCPUS="1"
MEMORY_GBS="8"

required_envs=(
  DB_BACKEND
  ADB_USER
  ADB_PASSWORD
  ADB_DSN
  ADB_VECTOR_DIM
  ADB_WALLET_PASSWORD
  ADB_WALLET_ZIP_B64
  ADB_WALLET_DIR
  OCI_GENAI_ENDPOINT
  OCI_GENAI_MGMT_ENDPOINT
  OCI_COMPARTMENT_ID
  OCI_MODEL_ID
  OCI_EMBEDDING_MODEL_ID
  ADMIN_USER
  ADMIN_PASS
)

missing=0
for v in "${required_envs[@]}"; do
  if [[ -z "${!v:-}" ]]; then
    echo "Missing env var: ${v}"
    missing=1
  fi
done
if [[ "${missing}" -ne 0 ]]; then
  echo "Export the missing env vars and re-run."
  exit 1
fi

echo "Checking for existing Container Instance: ${DISPLAY_NAME}"
EXISTING_CI_ID="$(oci container-instances container-instance list \
  --compartment-id "${COMPARTMENT_ID}" \
  --display-name "${DISPLAY_NAME}" \
  --query "data[0].id" \
  --raw-output 2>/dev/null || true)"

if [[ -n "${EXISTING_CI_ID}" && "${EXISTING_CI_ID}" != "null" ]]; then
  echo "Deleting existing Container Instance: ${EXISTING_CI_ID}"
  oci container-instances container-instance delete \
    --container-instance-id "${EXISTING_CI_ID}" \
    --force
  echo "Waiting for deletion to complete..."
  oci container-instances container-instance wait \
    --container-instance-id "${EXISTING_CI_ID}" \
    --wait-for-state DELETED
fi

oci container-instances container-instance create \
  --compartment-id "${COMPARTMENT_ID}" \
  --availability-domain "${AVAILABILITY_DOMAIN}" \
  --display-name "${DISPLAY_NAME}" \
  --shape "${SHAPE}" \
  --shape-config '{"ocpus":'"${OCPUS}"',"memoryInGBs":'"${MEMORY_GBS}"'}' \
  --containers '[{"displayName":"digital-twin","imageUrl":"'"${IMAGE}"'","environmentVariables":{"DB_BACKEND":"'"${DB_BACKEND}"'","ADB_USER":"'"${ADB_USER}"'","ADB_PASSWORD":"'"${ADB_PASSWORD}"'","ADB_DSN":"'"${ADB_DSN}"'","ADB_VECTOR_DIM":"'"${ADB_VECTOR_DIM}"'","ADB_WALLET_PASSWORD":"'"${ADB_WALLET_PASSWORD}"'","ADB_WALLET_ZIP_B64":"'"${ADB_WALLET_ZIP_B64}"'","ADB_WALLET_DIR":"'"${ADB_WALLET_DIR}"'","OCI_GENAI_ENDPOINT":"'"${OCI_GENAI_ENDPOINT}"'","OCI_GENAI_MGMT_ENDPOINT":"'"${OCI_GENAI_MGMT_ENDPOINT}"'","OCI_COMPARTMENT_ID":"'"${OCI_COMPARTMENT_ID}"'","OCI_MODEL_ID":"'"${OCI_MODEL_ID}"'","OCI_EMBEDDING_MODEL_ID":"'"${OCI_EMBEDDING_MODEL_ID}"'","ADMIN_USER":"'"${ADMIN_USER}"'","ADMIN_PASS":"'"${ADMIN_PASS}"'"}}]' \
  --vnics '[{"subnetId":"'"${SUBNET_ID}"'","isPublicIp":false}]'

echo "Done."
