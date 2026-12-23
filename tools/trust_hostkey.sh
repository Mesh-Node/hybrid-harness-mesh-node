#!/bin/sh
# Trust only the host keys whose fingerprints the node's own agent reported.
#
#   tools/trust_hostkey.sh <host> <SHA256:fp-or-bare-fp> [more fingerprints...]
#
# Backs up ~/.ssh/known_hosts, replaces the old entries for <host>, and adds each scanned key whose
# fingerprint is in the list. Prints how many keys it trusted, then checks with ssh-keygen -F.
set -eu
[ $# -ge 2 ] || { sed -n '2,7p' "$0"; exit 2; }
host=$1; shift
want=$(for f in "$@"; do printf '%s\n' "${f#SHA256:}"; done)
kh=$HOME/.ssh/known_hosts
tmp=$(mktemp)
ssh-keyscan -T 6 "$host" 2>/dev/null > "$tmp"
matched=$(mktemp)
while IFS= read -r line; do
  case "$line" in ''|\#*) continue ;; esac
  f=$(printf '%s\n' "$line" | ssh-keygen -lf - 2>/dev/null | awk '{print $2}')
  printf '%s\n' "$want" | grep -qxF "${f#SHA256:}" && printf '%s\n' "$line" >> "$matched"
done < "$tmp"
n=$(grep -c . "$matched" || true)
if [ "$n" -eq 0 ]; then
  echo "No presented key matches the reported fingerprints. known_hosts left as it was."
  rm -f "$tmp" "$matched"; exit 1
fi
touch "$kh"
cp "$kh" "$kh.bak-$(date +%Y%m%dT%H%M%S)"
ssh-keygen -R "$host" >/dev/null 2>&1 || true
cat "$matched" >> "$kh"
rm -f "$tmp" "$matched"
echo "Trusted $n key(s) for $host:"
ssh-keygen -F "$host" -l | grep -v '^#'
