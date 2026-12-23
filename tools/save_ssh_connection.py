#!/usr/bin/env python3
"""Save an SSH machine to this computer's Hermes Desktop through Hermes's own connection store.

    python3 tools/save_ssh_connection.py --label "Linux A" --host <tailnet-ip> --user <user> [--key ~/.ssh/id_ed25519_mesh]

The Desktop watches the store and connects by itself. Uses the Hermes checkout's interpreter so the
store's own validation (labels, duplicate SSH targets) applies. Backs the store up first.
"""
import argparse, os, shutil, subprocess, sys, time
from pathlib import Path

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
CHECKOUT = HERMES_HOME / "hermes-agent"

SNIPPET = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from hermes_cli import gateway_connections as gc
payload = json.loads(sys.argv[2])
pub, reg = gc.save_connection(payload)
print("saved", pub.get("id"), pub.get("label"), f"{pub.get('user')}@{pub.get('host')}")
print("connections:", [c["label"] for c in reg["connections"]])
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--key", default="")
    a = ap.parse_args()
    py = next((p for p in (CHECKOUT / "venv/bin/python", CHECKOUT / "venv/Scripts/python.exe") if p.exists()), None)
    if py is None:
        sys.exit(f"Hermes checkout interpreter not found under {CHECKOUT}")
    store = HERMES_HOME / "gateway-connections.json"
    if store.exists():
        shutil.copy2(store, store.with_name(store.name + time.strftime(".bak-%Y%m%dT%H%M%S")))
    payload = {"kind": "ssh", "label": a.label, "host": a.host, "user": a.user}
    if a.key:
        payload["keyPath"] = os.path.expanduser(a.key)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    import json
    sys.exit(subprocess.call([str(py), "-c", SNIPPET, str(CHECKOUT), json.dumps(payload)], env=env))


if __name__ == "__main__":
    main()
