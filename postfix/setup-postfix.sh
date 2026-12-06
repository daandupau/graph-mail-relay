#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 0 ]]; then
  echo "Usage: sudo ./setup-postfix.sh"
  exit 1
fi

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y postfix ca-certificates python3

if [[ ! -f /etc/postfix/main.cf ]]; then
  printf 'postfix postfix/main_mailer_type select Internet Site\npostfix postfix/mailname string %s\n' "$(hostname -f)" | debconf-set-selections
  DEBIAN_FRONTEND=noninteractive dpkg-reconfigure -phigh postfix
fi

if [[ ! -f /etc/postfix/main.cf ]]; then
  echo "Postfix configuration was not created. Check package logs with: journalctl -u postfix" >&2
  exit 1
fi

install -d -m 0755 /etc/postfix/transports
install -m 0755 "$SCRIPT_DIR/graph-mail-relay.py" /etc/postfix/transports/graph-mail-relay

if [[ ! -f /etc/postfix/transports/graph-mail-relay.env ]]; then
  umask 027
  cat > /etc/postfix/transports/graph-mail-relay.env <<EOF
GRAPH_TENANT_ID=${GRAPH_TENANT_ID:-}
GRAPH_CLIENT_ID=${GRAPH_CLIENT_ID:-}
GRAPH_CLIENT_SECRET=${GRAPH_CLIENT_SECRET:-}
GRAPH_SENDER=${GRAPH_SENDER:-beheer@dufort.nl}
EOF
fi

chown nobody:nogroup /etc/postfix/transports/graph-mail-relay.env 2>/dev/null || chown nobody:nobody /etc/postfix/transports/graph-mail-relay.env
chmod 0640 /etc/postfix/transports/graph-mail-relay.env

cat > /etc/postfix/transport <<'EOF'
* graph-relay:
EOF

postconf -e 'inet_interfaces=127.0.0.1,10.0.0.27'
postconf -e 'inet_protocols=ipv4'
postconf -e 'mynetworks=127.0.0.0/8,10.0.0.27/32'
postconf -e 'mydestination='
postconf -e 'relay_domains=*'
postconf -e 'transport_maps=hash:/etc/postfix/transport'
postconf -e 'smtp_tls_security_level=may'
postconf -e 'smtpd_relay_restrictions=permit_mynetworks,reject'

python3 - <<'PY'
from pathlib import Path

path = Path('/etc/postfix/master.cf')
lines = path.read_text(encoding='utf-8').splitlines()
output = []
index = 0
while index < len(lines):
    if lines[index].startswith('graph-relay unix '):
        index += 1
        while index < len(lines) and lines[index].startswith('  '):
            index += 1
        continue
    output.append(lines[index])
    index += 1

output.append('')
output.append('graph-relay unix - n n - - pipe')
output.append('  flags=RqX user=nobody argv=/etc/postfix/transports/graph-mail-relay --recipient ${recipient}')
path.write_text('\n'.join(output).rstrip() + '\n', encoding='utf-8')
PY

postmap /etc/postfix/transport

postfix check
systemctl enable --now postfix
postfix reload
