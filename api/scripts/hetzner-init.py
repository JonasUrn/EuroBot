#!/usr/bin/env python3
"""Initialize a fresh production Mongo cluster without printing credentials."""

import json
import subprocess

compose = ["docker", "compose", "-f", "docker-compose.prod.yml"]
config = json.loads(subprocess.check_output(compose + ["config", "--format", "json"]))
env = config["services"]["api"]["environment"]
payload = {
    key: env[key]
    for key in (
        "MONGO_ROOT_USERNAME",
        "MONGO_ROOT_PASSWORD",
        "MONGO_APP_USERNAME",
        "MONGO_APP_PASSWORD",
        "MONGO_AUDIT_USERNAME",
        "MONGO_AUDIT_PASSWORD",
        "DATABASE_NAME",
        "AUDIT_DATABASE_NAME",
    )
}
script = (
    "const cfg = "
    + json.dumps(payload)
    + ";\n"
    + r"""
const admin = db.getSiblingDB("admin");
if (!admin.auth(cfg.MONGO_ROOT_USERNAME, cfg.MONGO_ROOT_PASSWORD)) throw Error("Root authentication failed");
const audit = db.getSiblingDB(cfg.AUDIT_DATABASE_NAME);
audit.audit_log.createIndex({chain_id: 1, seq: 1}, {name: "audit_chain_seq_unique", unique: true});
audit.audit_log.createIndex({enterprise_id: 1, timestamp: -1}, {name: "audit_enterprise_time"});
audit.audit_log.createIndex({actor_id: 1, timestamp: -1}, {name: "audit_actor_time"});
if (!audit.getRole("auditAppendOnly")) audit.createRole({
  role: "auditAppendOnly", privileges: [{resource: {db: cfg.AUDIT_DATABASE_NAME, collection: "audit_log"}, actions: ["find", "insert"]}], roles: []
});
if (!admin.getUser(cfg.MONGO_APP_USERNAME)) admin.createUser({user: cfg.MONGO_APP_USERNAME, pwd: cfg.MONGO_APP_PASSWORD, roles: [{role: "readWrite", db: cfg.DATABASE_NAME}]});
if (!admin.getUser(cfg.MONGO_AUDIT_USERNAME)) admin.createUser({user: cfg.MONGO_AUDIT_USERNAME, pwd: cfg.MONGO_AUDIT_PASSWORD, roles: [{role: "auditAppendOnly", db: cfg.AUDIT_DATABASE_NAME}]});
print("Mongo users and audit indexes initialized");
"""
)
# A script file avoids mongosh's interactive echo of secret-bearing input.
subprocess.run(
    compose
    + ["exec", "-T", "mongo", "sh", "-c", "umask 077; cat > /tmp/eurobot-init.js"],
    input=script.encode(),
    check=True,
)
try:
    subprocess.run(
        compose
        + [
            "exec",
            "-T",
            "mongo",
            "mongosh",
            "--quiet",
            "--file",
            "/tmp/eurobot-init.js",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
finally:
    subprocess.run(
        compose + ["exec", "-T", "mongo", "rm", "-f", "/tmp/eurobot-init.js"],
        check=True,
    )
print("Mongo initialization completed")
