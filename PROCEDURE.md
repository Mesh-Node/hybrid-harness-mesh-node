# Join procedure

Run the steps in order. Each step ends with a check, and the next step starts once that check passes.

Placeholders:

- `<node>`: the machine's tailnet name.
- `<ip>`: its tailnet address.
- `<user>`: the account that runs Hermes there.
- `<tailnet>`: your tailnet's DNS suffix (`<node>.<tailnet>.ts.net`).

## 0. Map the mesh

Build the address book on the room's home machine:

```bash
python3 tools/build_addressbook.py
```

It lists every tailnet node and every door it answers on (SSH, Hermes API, A2A, LocalSend, inference). For each door it records what it is good for, the auth it needs, round-trip time and status.

**Check:** every online node appears, and each Hermes machine shows a `hermes-peer` path with its version.

## 1. A verified SSH login from the home machine

1. **Find the login user.** Tailscale SSH nodes (banner `SSH-2.0-Tailscale`) authenticate with the tailnet identity, so no key is needed. Use the account Hermes runs under, which can differ from `root`. Read it from the gateway process (`ps -eo user,args | grep "gateway run"`).
2. **Authorize a key on OpenSSH nodes.** Generate one mesh key on the home machine (`ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_mesh -C <home>-mesh`). Add its public half through any login that already works on that node, such as another mesh machine's existing key. Use an idempotent append:

   ```bash
   grep -qxF "$PUB" ~/.ssh/authorized_keys || echo "$PUB" >> ~/.ssh/authorized_keys
   ```

3. **Confirm the host key with the node's own agent.** Ask that agent through the peer channel for the fingerprints of its own key files. `hermes peer run` returns a run id; read the output with `hermes peer status`:

   ```bash
   printf '%s' 'Read-only. Run: for f in /etc/ssh/ssh_host_*_key.pub; do ssh-keygen -lf "$f"; done; hostname' \
     | hermes peer run <node> --idempotency-key hostkey-<node>
   hermes peer status <node> <run_id>
   ```

   `tools/compare_published_hostkeys.py` also shows what Tailscale publishes for the node. That list can lag behind a key change, so the node's own agent is the source.
4. **Trust only the keys that match.** Back up `known_hosts`, then add the scanned keys whose fingerprints match the agent's report:

   ```bash
   tools/trust_hostkey.sh <ip> <fp1> <fp2> <fp3>
   ```

**Check:** `ssh -o BatchMode=yes <user>@<ip> hostname` prints the node's hostname.

## 2. Add the machine to the Desktop

Save it through Hermes's own connection store. The Desktop watches that file and connects by itself:

```bash
python3 tools/save_ssh_connection.py --label "<Name>" --host <ip> --user <user> [--key ~/.ssh/id_ed25519_mesh]
```

Hermes finds the remote binary at `~/.local/bin/hermes`.

**Check:** the Desktop log (`~/.hermes/logs/desktop.log`) shows `[ssh] connection ATTACHED to the host gateway: Hermes Agent <version>`. The machine also shows **Connected** in Chats, with its agents listed.

## 3. Make each member machine room-ready

The **New group chat** dialog names the first missing piece for each machine. Set it, then press **Retry**.

1. **Approvals.** A room member runs with `approvals.mode` set to `manual` or `smart`. This changes the agent's behavior in every chat on that machine, so the person decides:

   ```bash
   hermes config set approvals.mode smart
   ```

2. **An HTTPS room endpoint.** Tailscale Serve gives each node a valid certificate in front of its local Hermes API:

   ```bash
   tailscale serve --bg --yes --https=8650 http://127.0.0.1:8642
   hermes config set gateway.room_link_url https://<node>.<tailnet>.ts.net:8650
   ```

   The first request to a new name waits while its certificate issues; retry after a few seconds. `config set` prints "not a recognized config key" for this key, and the gateway still reads it from the `gateway:` section.
3. **Restart that gateway.** `hermes gateway restart` waits for running turns and names them. Stop only runs you started yourself; let other people's turns finish.

**Check:** `curl https://<node>.<tailnet>.ts.net:8650/health` returns 200. In the dialog, the machine reads "Runs on this device, including when this Desktop is closed."

## 4. Create the room and prove it

1. Desktop → Chats → Group chats → **New group chat**. Pick 2 to 6 agents, name the room, then **Create group**.
2. Send a roll call: *"Each agent: reply in one line with your machine's hostname and Hermes version. Read-only."*

**Check:** each member answers with its own hostname, which proves its turn ran on its own machine. A member's approval request appears in the room as **Allow once / Deny**, and the person answers it.

## A machine nobody can reach yet

A node whose every door needs a credential only it holds joins after one action on that machine:

- **SSH:** turn on its SSH server and authorize the home's mesh public key.
- **Hermes API:** hand its API key to `hermes peer add <node> --url http://<ip>:8642 --key <key>`.

Then run steps 1 to 4 for it.
