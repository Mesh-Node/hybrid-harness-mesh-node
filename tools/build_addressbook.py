#!/usr/bin/env python3
"""Build this node's mesh address book (routing table) from live probes.

Every tailnet node, every address, every known door: what each path is good for, the auth it needs
(never the value), round-trip time, status, and who verified it when. Read-only on the network.

    python3 tools/build_addressbook.py [--out PATH]
"""
import argparse, json, os, shutil, socket, subprocess, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# port -> (protocol, workloads it suits, auth it needs)
DOORS = {
    8642: ("hermes-peer", ["agent-dm", "coordination"], "api_server key"),
    22: ("ssh", ["admin", "desktop-connection", "tunnel"], "ssh key or tailnet identity + verified host key"),
    9900: ("a2a", ["agent-dm"], "bearer token"),
    53317: ("localsend", ["files"], "localsend client cert"),
    13305: ("lemonade", ["inference"], "none"),
    8000: ("honcho", ["memory"], "deployment-specific"),
    9119: ("hermes-dashboard", ["desktop-connection"], "dashboard session token"),
}


def tailscale_bin():
    for c in (shutil.which("tailscale"), "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
              r"C:\Program Files\Tailscale\tailscale.exe"):
        if c and os.path.exists(c):
            return c
    raise SystemExit("tailscale CLI not found")


def tcp_rtt(host, port, t=2.5):
    s = time.time()
    try:
        with socket.create_connection((host, port), timeout=t):
            return round((time.time() - s) * 1000, 1)
    except OSError:
        return None


def get_json(url, t=3):
    try:
        with urllib.request.urlopen(url, timeout=t) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def held_peers():
    """`hermes peer list` -> {url: {peer, key_held}}. Names and URLs only."""
    out = {}
    try:
        txt = subprocess.run(["hermes", "peer", "list"], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return out
    for line in txt.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[1].startswith("http"):
            out[parts[1].rstrip("/")] = {"peer": parts[0], "key_held": "[key set]" in line}
    return out


def known_host_fps(ip):
    r = subprocess.run(["ssh-keygen", "-F", ip, "-l"], capture_output=True, text=True)
    return sorted({l.split()[2] for l in r.stdout.splitlines()
                   if l and not l.startswith("#") and len(l.split()) >= 3})


def relay_roster():
    try:
        return json.loads((Path.home() / ".hermes" / "bot_relay" / "roster.json").read_text()).get("agents", [])
    except Exception:
        return []


def slug(name):
    return (name or "").lower().replace("_", "-")


def build(p, me, peers, is_self, now):
    name = slug(p.get("HostName"))
    rec = {"names": {"tailnet": name, "dns": p.get("DNSName", "").rstrip(".")}, "os": p.get("OS"),
           "tags": p.get("Tags") or [], "online": bool(p.get("Online", is_self)), "self": is_self,
           "agents": [], "paths": []}
    if not rec["online"]:
        rec["last_seen"] = p.get("LastSeen")
        return name, rec
    tail = next((a for a in p.get("TailscaleIPs", []) if ":" not in a), None)
    lan = (p.get("CurAddr") or "").rsplit(":", 1)[0] or None
    for net, addr in (("tailnet", tail), ("lan", lan)):
        if not addr or addr.startswith("["):
            continue
        for port, (proto, good_for, auth) in DOORS.items():
            rtt = tcp_rtt(addr, port)
            if rtt is None:
                continue
            path = {"id": f"{name}/{net}/{proto}", "proto": proto, "net": net, "addr": f"{addr}:{port}",
                    "good_for": good_for, "auth": auth, "rtt_ms": rtt, "status": "reachable",
                    "verified_by": me, "verified_at": now}
            if proto == "hermes-peer":
                h = get_json(f"http://{addr}:{port}/health")
                if h and h.get("platform") == "hermes-agent":
                    held = peers.get(f"http://{addr}:{port}")
                    path.update(hermes_version=h.get("version"), peer_name=held["peer"] if held else None,
                                status="ready" if held and held["key_held"] else "needs-pairing")
            elif proto == "ssh":
                fps = known_host_fps(addr)
                path.update(host_key_fps=fps, status="ready" if fps else "host-key-unverified")
            elif proto == "lemonade" and get_json(f"http://{addr}:{port}/api/v1/health"):
                path["status"] = "ready"
            rec["paths"].append(path)
    return name, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path.home() / ".hermes" / "mesh" / "addressbook.json"))
    args = ap.parse_args()
    now = int(time.time())
    st = json.loads(subprocess.check_output([tailscale_bin(), "status", "--json"]))
    me = slug(st["Self"]["HostName"])
    peers = held_peers()
    plist = [(st["Self"], True)] + [(p, False) for p in (st.get("Peer") or {}).values()]
    nodes = {}
    with ThreadPoolExecutor(12) as ex:
        for name, rec in ex.map(lambda a: build(a[0], me, peers, a[1], now), plist):
            if not name.startswith("tailscale-ssh-console"):
                nodes[name] = rec
    for row in relay_roster():  # agents a Desktop relay has seen, keyed by its connection id
        cid = slug(row.get("connection_id"))
        if cid in nodes:
            nodes[cid]["agents"].append({"handle": row.get("handle"), "profile": row.get("profile"),
                                         "title": row.get("title") or None, "seen_via": "desktop-relay"})
    book = {"schema": "mesh-addressbook/0", "node": me, "generated_at": now,
            "merge_rule": "per path id, newest verified_at wins; learned paths stay 'hint' until verified locally",
            "secrets": "none: 'auth' names what a path needs, never the value", "nodes": nodes}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(book, indent=1))
    for n, r in nodes.items():
        ready = [p["proto"] + "/" + p["net"] for p in r["paths"] if p["status"] == "ready"]
        print(f"{n:<16} {'online ' if r['online'] else 'offline'} ready: {', '.join(ready) or '-'}")
    print(out)


if __name__ == "__main__":
    main()
