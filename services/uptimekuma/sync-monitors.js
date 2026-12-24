/**
 * Keep Uptime Kuma Docker Container monitors in sync with host containers.
 *
 * Runs inside the louislam/uptime-kuma:2 image (for its bundled Node modules),
 * sharing admin_uptimekuma's network namespace and the host Docker socket.
 * Authenticates via Uptime Kuma's loginByToken using the JWT secret stored in
 * kuma.db, so no admin password is stored in plain text.
 */
const crypto = require("crypto");
const http = require("http");
const jwt = require("jsonwebtoken");
const sqlite3 = require("@louislam/sqlite3");
const { io } = require("socket.io-client");

const DB_PATH = "/app/data/kuma.db";
const KUMA_URL = process.env.UPTIME_KUMA_URL || "http://127.0.0.1:3001";
const REMOVE_STALE = process.env.SYNC_REMOVE_STALE === "true";
const CHECK_INTERVAL = 60;
const DOCKER_HOST_NAME = "Local Docker";
const NOTIFICATION_NAME = "Discord";

function readAuth() {
    return new Promise((resolve, reject) => {
        const db = new sqlite3.Database(DB_PATH, sqlite3.OPEN_READONLY, (err) => {
            if (err) return reject(err);
            db.get("SELECT value FROM setting WHERE key = 'jwtSecret'", (err, secretRow) => {
                if (err || !secretRow) return reject(err || new Error("jwtSecret not found"));
                db.get("SELECT username, password FROM user WHERE active = 1 ORDER BY id LIMIT 1", (err, user) => {
                    db.close();
                    if (err || !user) return reject(err || new Error("No active user found"));
                    const h = crypto.createHash("shake256", { outputLength: 16 }).update(user.password).digest("hex");
                    resolve({ token: jwt.sign({ username: user.username, h }, secretRow.value) });
                });
            });
        });
    });
}

function listContainers() {
    // Skip the temporary sync helper container itself.
    const selfName = process.env.SYNC_CONTAINER_NAME || "";
    return new Promise((resolve, reject) => {
        const req = http.request(
            { socketPath: "/var/run/docker.sock", path: "/containers/json?all=true", method: "GET" },
            (res) => {
                let body = "";
                res.on("data", (chunk) => (body += chunk));
                res.on("end", () => {
                    try {
                        const containers = JSON.parse(body).filter(
                            (c) => !selfName || !(c.Names || []).includes(`/${selfName}`)
                        );
                        resolve(containers.flatMap((c) => c.Names || []).map((name) => name.replace(/^\//, "")));
                    } catch (err) {
                        reject(err);
                    }
                });
            }
        );
        req.on("error", reject);
        req.end();
    });
}

function emitAck(socket, event, ...args) {
    return new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error(`${event} timed out`)), 15000);
        socket.emit(event, ...args, (res) => {
            clearTimeout(timer);
            if (res && res.ok) resolve(res);
            else reject(new Error(`${event} failed: ${res ? res.msg : "no response"}`));
        });
    });
}

async function main() {
    const { token } = await readAuth();
    const containers = await listContainers();
    const socket = io(KUMA_URL, { transports: ["websocket", "polling"], reconnection: false });

    try {
        await new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error("Socket connection timed out")), 15000);
            socket.on("connect", () => { clearTimeout(timer); resolve(); });
            socket.on("connect_error", (err) => { clearTimeout(timer); reject(err); });
        });

        const lists = {};
        const needed = ["monitorList", "dockerHostList", "notificationList"];
        await new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error("Timed out receiving lists")), 15000);
            for (const event of needed) {
                socket.once(event, (data) => {
                    lists[event] = data;
                    if (needed.every((e) => e in lists)) { clearTimeout(timer); resolve(); }
                });
            }
            emitAck(socket, "loginByToken", token).catch((err) => { clearTimeout(timer); reject(err); });
        });

        const host = lists.dockerHostList.find((h) => h.name === DOCKER_HOST_NAME);
        const notification = lists.notificationList.find((n) => n.name === NOTIFICATION_NAME) || lists.notificationList.find((n) => n.isDefault);
        if (!host) throw new Error(`Docker host '${DOCKER_HOST_NAME}' not found`);
        if (!notification) throw new Error(`Notification '${NOTIFICATION_NAME}' not found`);

        const existing = Object.values(lists.monitorList || {}).filter((m) => m.type === "docker" && m.docker_host === host.id);
        const byContainer = new Map(existing.map((m) => [m.docker_container, m]));
        let added = 0;

        for (const name of containers) {
            if (byContainer.has(name)) continue;
            await emitAck(socket, "add", {
                type: "docker",
                name,
                active: true,
                interval: CHECK_INTERVAL,
                retryInterval: CHECK_INTERVAL,
                resendInterval: 0,
                maxretries: 0,
                accepted_statuscodes: ["200-299"],
                docker_host: host.id,
                docker_container: name,
                notificationIDList: { [notification.id]: true },
                kafkaProducerBrokers: [],
                kafkaProducerSaslOptions: { mechanism: "None" },
                conditions: [],
            });
            console.log(`[sync-monitors] Added monitor for ${name}`);
            added++;
        }

        let removed = 0;
        if (REMOVE_STALE) {
            for (const monitor of existing) {
                if (containers.includes(monitor.docker_container)) continue;
                if (monitor.name !== monitor.docker_container) continue;
                await emitAck(socket, "deleteMonitor", monitor.id, false);
                console.log(`[sync-monitors] Removed stale monitor for ${monitor.docker_container}`);
                removed++;
            }
        }

        console.log(`[sync-monitors] ${containers.length} containers, ${existing.length} monitors, +${added} added, -${removed} removed`);
    } finally {
        socket.disconnect();
    }
}

main().catch((err) => {
    console.error("[sync-monitors] Error:", err.message);
    process.exit(1);
});
