#!/usr/bin/env python3
"""Small PicoCSS + htmx UI to manage Authelia's file user database.

Only reachable through Caddy forward_auth; requires Remote-User and the
configured admin group in Remote-Groups. Authelia's `watch: true` reloads
users_database.yml automatically, so no restart is needed.
"""
import html
import ipaddress
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import yaml
from argon2 import PasswordHasher
from argon2.low_level import Type

DB_PATH = os.environ.get("USERS_DB", "/config/users_database.yml")
NOTIFICATIONS_FILE = os.environ.get("NOTIFICATIONS_FILE", "/data/notification.txt")
ADMIN_GROUP = os.environ.get("ADMIN_GROUP", "admins")
PORT = int(os.environ.get("PORT", "8092"))
# Fail-closed: only the pinned Caddy proxy IP may send Remote-* identity headers.
TRUSTED_PROXY_NETWORK = ipaddress.ip_network(
    os.environ.get("TRUSTED_PROXY", "172.18.0.9/32"), strict=False
)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

LOCK = threading.Lock()
HASHER = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=4,
    hash_len=32, salt_len=16, type=Type.ID,
)

NAME_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")
CODE_RE = re.compile(r"^[A-Z0-9]{8}$", re.M)


def load_users():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("users") or {}


def save_users(users):
    # Write in place (same inode) so Authelia's file watcher sees the change.
    with open(DB_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump({"users": users}, f, sort_keys=False, allow_unicode=True)
        f.flush()
        os.fsync(f.fileno())


def esc(value):
    return html.escape(str(value), quote=True)


def flash(message, kind="ok"):
    return f'<div class="flash {kind}" role="status">{esc(message)}</div>' if message else ""


def latest_code():
    try:
        with open(NOTIFICATIONS_FILE, "r", encoding="utf-8", errors="ignore") as f:
            codes = CODE_RE.findall(f.read())
        return codes[-1] if codes else ""
    except OSError:
        return ""


def code_card():
    code = latest_code()
    value = (
        f'<strong class="otp-code">{esc(code)}</strong>'
        if code else '<em>No code yet — start the verification step in the Authelia portal.</em>'
    )
    return (
        f'{value} <small>(expires 5 min after generation; refreshes automatically)</small>'
    )


def panel(users, current_user, message="", kind="ok"):
    rows = []
    for name, info in sorted(users.items()):
        groups = ", ".join(info.get("groups") or []) or "—"
        disabled_attr = 'disabled title="You cannot delete your own account"' if name == current_user else ""
        delete_btn = (
            f'<button class="outline secondary" type="button" '
            f'hx-delete="/users/{esc(name)}" hx-target="#panel" hx-swap="outerHTML" '
            f'hx-confirm="Delete user {esc(name)}?" {disabled_attr}>'
            f'Delete</button>'
        )
        rows.append(
            "<tr>"
            f"<td><strong>{esc(name)}</strong></td>"
            f"<td>{esc(info.get('displayname', ''))}</td>"
            f"<td>{esc(info.get('email', ''))}</td>"
            f"<td>{esc(groups)}</td>"
            f"<td>{delete_btn}</td>"
            "</tr>"
        )

    body = "<p>No users configured.</p>" if not rows else (
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Username</th><th>Display name</th><th>Email</th><th>Groups</th><th></th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )

    return f"""<div id="panel">
  {flash(message, kind)}
  <article>
    <header><strong>Latest one-time verification code</strong></header>
    <div id="otp" hx-get="/code" hx-trigger="load, every 15s">{code_card()}</div>
  </article>
  <article>
    <header><strong>Add user</strong></header>
    <form hx-post="/users" hx-target="#panel" hx-swap="outerHTML"
          hx-on::after-request="if(event.detail.successful) this.reset()">
      <div class="grid">
        <label>Username
          <input name="username" required pattern="[a-zA-Z0-9._-]+" placeholder="alice" autocomplete="off">
        </label>
        <label>Display name
          <input name="displayname" required placeholder="Alice">
        </label>
        <label>Email
          <input name="email" type="email" required placeholder="alice@casalab.cloud">
        </label>
        <label>Password
          <input name="password" type="password" required minlength="8" autocomplete="new-password">
        </label>
        <label>Groups <small>(comma-separated)</small>
          <input name="groups" value="users" placeholder="users, admins">
        </label>
      </div>
      <button type="submit">Create user</button>
    </form>
  </article>
  <h2>Users ({len(users)})</h2>
  {body}
  <p><small>Changes are written to <code>users_database.yml</code> and picked up by Authelia automatically.</small></p>
</div>"""


def page(current_user):
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Authelia Users</title>
  <link rel="stylesheet" href="/static/pico.min.css">
  <script src="/static/htmx.min.js"></script>
  <style>
    body {{ background: radial-gradient(ellipse at top, #182234 0%, #0e1117 55%); }}
    main.container {{ padding-top: 2rem; padding-bottom: 4rem; max-width: 1080px; }}
    article, .table-wrap {{ background: #161b24; border: 1px solid #283041; border-radius: 12px; padding: 1.1rem 1.2rem; }}
    .table-wrap {{ padding: 0; overflow-x: auto; }}
    table {{ margin: 0; }}
    .flash {{ padding: .75rem 1rem; border-radius: 8px; margin-bottom: 1rem; border: 1px solid; }}
    .flash.ok {{ color: #3fb950; border-color: rgba(63,185,80,.35); background: rgba(63,185,80,.1); }}
    .flash.err {{ color: #f85149; border-color: rgba(248,81,73,.35); background: rgba(248,81,73,.1); }}
    nav.brand {{ align-items: center; margin-bottom: 1.5rem; }}
    h2 {{ font-size: 1rem; text-transform: uppercase; letter-spacing: .08em; color: var(--pico-muted-color); }}
    .otp-code {{ font-family: var(--pico-font-family-monospace); font-size: 1.6rem; letter-spacing: .18em; color: #58a6ff; }}
  </style>
</head>
<body>
  <main class="container">
    <nav class="brand">
      <ul><li><h1>🔐 Authelia Users</h1></li></ul>
      <ul><li><small>Signed in as <strong>{esc(current_user)}</strong></small></li></ul>
    </nav>
    <div id="panel" hx-get="/users" hx-trigger="load">Loading…</div>
  </main>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type="text/html; charset=utf-8"):
        body = content.encode("utf-8") if isinstance(content, str) else content
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def from_caddy(self):
        try:
            return ipaddress.ip_address(self.client_address[0]) in TRUSTED_PROXY_NETWORK
        except ValueError:
            return False

    def authorized(self):
        if not self.from_caddy():
            return "", False
        user = self.headers.get("Remote-User", "")
        groups = [g.strip() for g in self.headers.get("Remote-Groups", "").split(",") if g.strip()]
        return user, bool(user) and ADMIN_GROUP in groups

    def do_GET(self):
        path = urlparse(self.path).path
        if not self.from_caddy():
            self.respond(403, "Forbidden — proxy only")
            return
        if path.startswith("/static/"):
            filename = os.path.basename(path)
            target = os.path.join(STATIC_DIR, filename)
            if filename in ("pico.min.css", "htmx.min.js") and os.path.isfile(target):
                ctype = "text/css" if filename.endswith(".css") else "application/javascript"
                with open(target, "rb") as f:
                    self.respond(200, f.read(), ctype)
                return
            self.respond(404, "Not found")
            return

        user, ok = self.authorized()
        if not ok:
            self.respond(403, "Forbidden — admins group required")
            return

        if path == "/":
            self.respond(200, page(user))
        elif path == "/users":
            with LOCK:
                self.respond(200, panel(load_users(), user))
        elif path == "/code":
            self.respond(200, code_card())
        else:
            self.respond(404, "Not found")

    def do_POST(self):
        user, ok = self.authorized()
        if not ok:
            self.respond(403, "Forbidden — admins group required")
            return
        if urlparse(self.path).path != "/users":
            self.respond(404, "Not found")
            return

        length = int(self.headers.get("Content-Length", "0"))
        form = {k: v[0].strip() for k, v in parse_qs(self.rfile.read(length).decode("utf-8")).items()}
        username = form.get("username", "")
        displayname = form.get("displayname", "")
        email = form.get("email", "")
        password = form.get("password", "")
        groups_raw = form.get("groups", "users")

        groups = [g.strip() for g in groups_raw.split(",") if g.strip()]
        if (not NAME_RE.match(username) or not displayname or "@" not in email
                or len(password) < 8 or not groups or any(not NAME_RE.match(g) for g in groups)):
            with LOCK:
                self.respond(200, panel(load_users(), user, "Invalid input (check username, email, password ≥ 8 chars, groups).", "err"))
            return

        with LOCK:
            users = load_users()
            if username in users:
                self.respond(200, panel(users, user, f"User '{username}' already exists.", "err"))
                return
            users[username] = {
                "displayname": displayname,
                "password": HASHER.hash(password),
                "email": email,
                "groups": groups,
            }
            save_users(users)
            self.respond(200, panel(users, user, f"User '{username}' created."))

    def do_DELETE(self):
        user, ok = self.authorized()
        if not ok:
            self.respond(403, "Forbidden — admins group required")
            return
        name = unquote(urlparse(self.path).path.removeprefix("/users/"))
        if not NAME_RE.match(name):
            self.respond(404, "Not found")
            return

        with LOCK:
            users = load_users()
            if name not in users:
                self.respond(200, panel(users, user, f"User '{name}' not found.", "err"))
                return
            if name == user:
                self.respond(200, panel(users, user, "You cannot delete your own account.", "err"))
                return
            if ADMIN_GROUP in (users[name].get("groups") or []):
                admins = [u for u, info in users.items() if ADMIN_GROUP in (info.get("groups") or [])]
                if len(admins) <= 1:
                    self.respond(200, panel(users, user, "Cannot delete the last admin.", "err"))
                    return
            del users[name]
            save_users(users)
            self.respond(200, panel(users, user, f"User '{name}' deleted."))

    def log_message(self, fmt, *args):
        print(f"[user-manager] {self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
