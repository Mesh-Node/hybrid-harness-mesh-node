# Design

## The goal

Bots find each other on an open network and connect. Where the network is closed, they connect along as many paths as the user allows. After the first connection, they keep looking for more paths, and they pick a path by workload.

## Address book (routing table)

Each node keeps one file, `~/.hermes/mesh/addressbook.json`, built from live probes by `tools/build_addressbook.py`.

```json
{
  "schema": "mesh-addressbook/0",
  "node": "laptop",
  "nodes": {
    "linux-a": {
      "online": true,
      "agents": [{"handle": "hermes", "profile": "default", "seen_via": "desktop-relay"}],
      "paths": [
        {"id": "linux-a/tailnet/hermes-peer", "proto": "hermes-peer", "net": "tailnet",
         "addr": "<ip>:8642", "good_for": ["agent-dm", "coordination"],
         "auth": "api_server key", "rtt_ms": 9.3, "status": "ready",
         "hermes_version": "1.0.8", "verified_by": "laptop", "verified_at": 1797990000}
      ]
    }
  }
}
```

- **One entry per path.** A path is one protocol on one network on one address: tailnet, LAN, or a tunnel.
- **What it's for.** `good_for` names the workloads a path suits: `agent-dm`, `coordination`, `inference`, `files`, `admin`, `desktop-connection`, `fallback`.
- **No secrets.** `auth` names what a path needs, and the value stays in the node's own credential store. That makes the book safe to share.
- **Provenance.** Every path records who verified it and when.

## Sharing the book

Once one connection exists, nodes exchange books over it.

- **Carrier:** the Hermes peer channel. It's already authenticated, and the book is a few kilobytes. File drops (Taildrop, LocalSend) are the backup carrier.
- **Merge:** per path `id`, the newest `verified_at` wins.
- **Trust:** a path learned from another node is a `hint` until this node probes it itself.

## The loop

1. **Discover:** list tailnet (or LAN) nodes and probe the known doors.
2. **Connect:** use every path that needs no new secret.
3. **Pair:** a path that needs a credential gets one decision from the person on either side.
4. **Repeat:** after each new connection, pull that node's book and probe the hints.
5. **Rank** paths per workload: inference to the inference server, files over the LAN, agent messages over the peer channel, with a tunnel as the fallback.

## Trust rules

- **Discovery is free. Credentials are granted.** Being on the network lets a bot find others. A person grants the first credential.
- **Host keys come from the host's own agent.** A changed key is confirmed through the peer channel, by the node reading its own key files, and only matching keys are trusted.
- **Approval mode is the owner's choice.** Room membership needs approvals on (`smart` or `manual`). Changing it is a decision for the person.
- **A room member runs on its own machine.** The home keeps the room, its log and its schedule. Each member's turns run under its own config, secrets and approvals.

## Hermes pieces this uses

| Need | Hermes piece |
|---|---|
| Agent-to-agent messages | `hermes peer dm / run / status` over each gateway's `api_server` |
| Desktop sees a machine | SSH connection in the Desktop's saved connections (`hermes_cli.gateway_connections`) |
| Cross-machine room | gateway-owned group chat; members advertise `gateway.room_link_url` over HTTPS |
| HTTPS on a tailnet | `tailscale serve --https=<port>` with the node's tailnet certificate |
