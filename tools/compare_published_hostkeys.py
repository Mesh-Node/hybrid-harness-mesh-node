#!/usr/bin/env python3
"""Compare the SSH host keys a node presents with the keys Tailscale publishes for it.

    python3 tools/compare_published_hostkeys.py <tailnet-ip> [<tailnet-ip> ...]

A match is good evidence. A mismatch means the node changed its keys or something is in between:
confirm with the node's own agent (PROCEDURE.md step 1.3) before trusting anything.
"""
import base64, hashlib, json, os, shutil, subprocess, sys


def tailscale_bin():
    for c in (shutil.which("tailscale"), "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        if c and os.path.exists(c):
            return c
    raise SystemExit("tailscale CLI not found")


def fp(keyline):
    t, b = keyline.split()[:2]
    return t, "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(b)).digest()).decode().rstrip("=")


def main(ips):
    st = json.loads(subprocess.check_output([tailscale_bin(), "status", "--json"]))
    published = {}
    for p in (st.get("Peer") or {}).values():
        for ip in p.get("TailscaleIPs", []):
            published[ip] = (p.get("HostName"), {fp(k) for k in (p.get("sshHostKeys") or [])})
    for ip in ips:
        name, pub = published.get(ip, ("?", set()))
        scan = subprocess.run(["ssh-keyscan", "-T", "6", ip], capture_output=True, text=True).stdout.splitlines()
        seen = [fp(" ".join(l.split()[1:])) for l in scan if l and not l.startswith("#")]
        print(f"{name} {ip}")
        print("  published:", sorted(pub) or "none (OpenSSH node, or keys not published)")
        print("  presented:", seen)
        print("  match    :", [s for s in seen if s in pub] or "none: confirm with the node's own agent")


if __name__ == "__main__":
    main(sys.argv[1:] or sys.exit(__doc__))
