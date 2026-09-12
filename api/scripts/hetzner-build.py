#!/usr/bin/env python3
"""Build local images without loading the credentials file into a shell."""

import json
import subprocess
from pathlib import Path

config = json.loads(
    subprocess.check_output(
        [
            "docker",
            "compose",
            "-f",
            "docker-compose.prod.yml",
            "config",
            "--format",
            "json",
        ]
    )
)
env = config["services"]["api"]["environment"]
for name, folder in [("web", "web"), ("landing", "landing-page")]:
    command = ["docker", "build", "-t", f"eurobot-{name}:ed7bdbf-local"]
    if name == "web":
        command += [
            "--build-arg",
            "NEXT_PUBLIC_API_URL=https://" + env["API_DOMAIN"],
            "--build-arg",
            "NEXT_PUBLIC_ADMIN_HOST=" + env["ADMIN_DOMAIN"],
        ]
    command += ["source/" + folder]
    with Path(f"build-{name}.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    print(name + " image built", flush=True)
