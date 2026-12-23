# Hybrid Harness Mesh Node Solution

**One Hermes Desktop that sees every machine on your tailnet, plus a group chat where their agents talk, built by an agent with a person making the trust calls.**

This is the reference solution for connecting Hermes machines into one mesh. It was run end to end on a four-machine tailnet (one macOS laptop, three Linux boxes). Each Linux machine joined the laptop's Desktop over SSH, and all four agents were seated in one group chat room called **Open Mesh**. A roll call proved it: each agent answered with its own hostname and Hermes version, from its own machine.

## Why "hybrid harness"

The harness (the agent) does the work that can be checked:

- It finds every node and every open door.
- It verifies host keys with each node's own agent, and saves connections through Hermes's own writer.
- It sets up HTTPS endpoints, creates the room, and runs the roll call.

The person makes the decisions that grant trust:

- The first credential on a machine nobody can reach yet.
- Changing a machine's approval mode.
- Each "Allow once" a member asks for inside the room.

That split is the design. Every step below ends in a check the harness can run itself.

## What is here

| Path | What it is |
|---|---|
| [PROCEDURE.md](PROCEDURE.md) | The join procedure, step by step, each step with its check |
| [DESIGN.md](DESIGN.md) | Address book, path discovery, redundancy, and the trust rules |
| [tools/build_addressbook.py](tools/build_addressbook.py) | Builds this node's address book (routing table) from live probes |
| [tools/compare_published_hostkeys.py](tools/compare_published_hostkeys.py) | Compares the host keys a node presents with the ones Tailscale publishes for it |
| [tools/trust_hostkey.sh](tools/trust_hostkey.sh) | Adds only the host keys whose fingerprints the node's own agent reported |
| [tools/save_ssh_connection.py](tools/save_ssh_connection.py) | Saves an SSH machine to the Desktop through Hermes's connection store |

## Requirements

- Hermes Agent 1.0.6 or later on every machine, Hermes Desktop on the machine that hosts the room.
- Every machine on one tailnet, with MagicDNS and HTTPS certificates turned on.
- Each member machine's gateway running the `api_server` platform.

## Status

Reference solution, published to compare against other builds of the same task. The procedure is the tested part. The tools are small helpers for it, and the plugin that automates the whole loop comes after the comparison.

## Results from the reference run

| Machine | Path into the Desktop | Room member |
|---|---|---|
| Laptop (macOS) | local | yes, room home |
| Linux A | Tailscale SSH | yes |
| Linux B | Tailscale SSH | yes |
| Linux C | OpenSSH with a key added through Linux A's existing login | yes |
| Windows | Hermes API and A2A reachable, both need its own credential | waits on one action on that machine |

The Windows node is the boundary case. An agent can find it and reach its doors. Its first credential comes from a person at that machine, and from there the same procedure applies.

---

MIT license. GarageAGI.
