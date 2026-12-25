# Server Security

## SSH

### Generate SSH Key Pair

```bash
ssh-keygen -b 4096 -t ed25519 -f ~/.ssh/id_homelab -C "homelab key"
```

- Save the private key securely on your client machine
- Copy the public key to the server:
  ```bash
  ssh-copy-id -i ~/.ssh/id_homelab.pub user@server-ip
  ```

### SSH Configuration

Edit `/etc/ssh/sshd_config` and ensure these settings:

```
Port 8651
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
```

Restart SSH after changes (keep your existing SSH session open until a new connection through Caddy is verified):
```bash
sudo systemctl restart sshd
```

SSH enters through Caddy's Layer 4 proxy (`services/caddy/Caddyfile`, public port 22) which forwards SSH connections to the host's `127.0.0.1:8651`. Direct external access to 8651 stays blocked by UFW; LAN/VPN clients can be allowed direct 8651 as a break-glass path. Because sshd only sees Caddy's Docker gateway IP, the `[ssh]` fail2ban jail ignores Docker bridge ranges — key-only SSH and `MaxAuthTries 3` are the primary brute-force defenses.

## Fail2Ban

Fail2Ban scans log files and bans IPs with too many failed login attempts.

### Installation

```bash
sudo apt install fail2ban
```

### Configuration

Copy the jail and Authelia filter configuration files:

```bash
cp ../config/fail2ban/jail.local /etc/fail2ban/jail.local
cp ../config/fail2ban/authelia.local /etc/fail2ban/filter.d/authelia.local
sudo systemctl restart fail2ban
```

The `[authelia]` jail reads `/home/homelab/services/authelia/storage/authelia.log` and bans IPs with repeated failed logins (LAN/VPN ranges are ignored via `ignoreip`).

## UFW (Uncomplicated Firewall)

UFW provides a user-friendly interface for managing iptables firewall rules.

### Installation

```bash
sudo apt install ufw
```

### Default Policies

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
```

### Allow Services

```bash
# SSH via Caddy's Layer 4 proxy (public 22 -> host 8651)
sudo ufw allow 22/tcp

# Optional break-glass direct SSH from LAN/VPN to host sshd on 8651
sudo ufw allow from 192.168.1.0/24 to any port 8651 proto tcp
sudo ufw allow from 192.168.255.0/24 to any port 8651 proto tcp

# Web services
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# OpenVPN
sudo ufw allow 1194/udp
```

### Enable Firewall

```bash
sudo ufw enable
sudo ufw status verbose
```

Only ports 22/80/443 (Caddy, including the L4 SSH proxy) and 1194/udp (OpenVPN) are exposed externally; port 8651 (host sshd) is deliberately not exposed to the Internet. Internal services are never published; Caddy talks to apps over `homelab_network_proxy` and to Authelia / its user manager over the isolated `homelab_auth` network (`docker network create homelab_auth`).
