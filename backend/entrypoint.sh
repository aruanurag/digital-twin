#!/bin/sh
set -e

# If wallet zip is provided as base64, expand it at runtime
if [ -n "${ADB_WALLET_ZIP_B64}" ]; then
  mkdir -p /app/wallet
  echo "$ADB_WALLET_ZIP_B64" | base64 -d > /tmp/wallet.zip
  unzip -o /tmp/wallet.zip -d /app/wallet >/dev/null
  rm -f /tmp/wallet.zip
fi

# Fix sqlnet.ora to use absolute wallet path if present
if [ -f /app/wallet/sqlnet.ora ]; then
  sed -i "s|DIRECTORY=\"?\/network\/admin\"|DIRECTORY=\"/app/wallet\"|g" /app/wallet/sqlnet.ora || true
fi

# Ensure TNS_ADMIN and wallet dir are set for python-oracledb
if [ -d /app/wallet ]; then
  export ADB_WALLET_DIR="${ADB_WALLET_DIR:-/app/wallet}"
  export TNS_ADMIN="${ADB_WALLET_DIR}"
fi

exec python -m app.main
