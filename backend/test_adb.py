import os
from pathlib import Path
import oracledb

adb_user = os.getenv("ADB_USER", "")
adb_password = os.getenv("ADB_PASSWORD", "")
adb_dsn = os.getenv("ADB_DSN", "")
adb_wallet_dir = os.getenv("ADB_WALLET_DIR", "")
adb_wallet_password = os.getenv("ADB_WALLET_PASSWORD", "")

print("ADB_DSN=", adb_dsn)
print("ADB_WALLET_DIR=", adb_wallet_dir)

if adb_wallet_dir:
    os.environ["TNS_ADMIN"] = adb_wallet_dir

print("TNS_ADMIN=", os.environ.get("TNS_ADMIN"))

# show tnsnames entries if available
if adb_wallet_dir:
    tns = Path(adb_wallet_dir) / "tnsnames.ora"
    if tns.exists():
        print("tnsnames.ora:")
        print(tns.read_text())
    else:
        print("tnsnames.ora not found")

try:
    conn = oracledb.connect(
        user=adb_user,
        password=adb_password,
        dsn=adb_dsn,
        config_dir=adb_wallet_dir or None,
        wallet_location=adb_wallet_dir or None,
        wallet_password=adb_wallet_password or None,
    )
    cur = conn.cursor()
    cur.execute("select sysdate from dual")
    print("Connected. sysdate:", cur.fetchone())
    conn.close()
except Exception as exc:
    print("Connection failed:", exc)
    raise
