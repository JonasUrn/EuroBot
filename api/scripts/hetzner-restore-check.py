#!/usr/bin/env python3
"""Read-only recovery drill in temporary containers; never touches live volumes."""

import json
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

base = Path("/opt/eurobot")
compose = ["docker", "compose", "-f", str(base / "docker-compose.prod.yml")]
cfg = json.loads(subprocess.check_output(compose + ["config", "--format", "json"]))
env = cfg["services"]["api"]["environment"]
archive = sorted((base / "backups").glob("*.tar.gz"))[-1]
containers = []
with tempfile.TemporaryDirectory(prefix="eurobot-restore-", dir=base) as directory:
    try:
        with tarfile.open(archive) as data:
            data.extractall(directory, filter="data")
        volumes = Path(directory) / "volumes"
        for service, volume, destination in [
            ("mongo", "eurobot_mongo_data", "/data/db"),
            ("chroma", "eurobot_chroma_data", "/data"),
        ]:
            name = "eurobot-restore-check-" + service
            command = [
                "docker",
                "run",
                "-d",
                "--name",
                name,
                "--network",
                "none",
                "-v",
                str(volumes / volume) + ":" + destination,
                cfg["services"][service]["image"],
            ]
            if service == "mongo":
                command += ["--auth"]
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
            containers.append(name)
        script = (
            "const c="
            + json.dumps(
                {
                    "u": env["MONGO_ROOT_USERNAME"],
                    "p": env["MONGO_ROOT_PASSWORD"],
                    "audit": env["AUDIT_DATABASE_NAME"],
                }
            )
            + ";\n"
            + """
const admin=db.getSiblingDB("admin");
if (!admin.auth(c.u,c.p)) throw Error("Authentication failed");
if (db.getSiblingDB(c.audit).audit_log.getIndexes().length < 4) throw Error("Audit indexes missing");
"""
        )
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                containers[0],
                "sh",
                "-c",
                "umask 077; cat > /tmp/check.js",
            ],
            input=script.encode(),
            check=True,
        )
        for _attempt in range(30):
            result = subprocess.run(
                [
                    "docker",
                    "exec",
                    containers[0],
                    "mongosh",
                    "--quiet",
                    "--file",
                    "/tmp/check.js",
                ],
                capture_output=True,
            )
            if result.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Restored Mongo authentication/index check failed")
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "container:" + containers[1],
                "--entrypoint",
                "python",
                "eurobot-api:ed7bdbf-local",
                "-c",
                "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v2/heartbeat', timeout=10)",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        print("PASS: restored Mongo credentials/audit indexes and Chroma heartbeat")
    finally:
        for name in containers:
            subprocess.run(
                ["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, check=True
            )
