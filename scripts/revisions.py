#!/usr/bin/env python3
"""Plan exact-kernel rebuilds and check the revision again under the job lock."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KERNEL = re.compile(r"[0-9][A-Za-z0-9._+-]*-Unraid")
MODULE = "arctic_fan_controller.ko"
MANIFEST = "build-manifest.json"


def revision(value):
    if type(value) is not int or not 1 <= value <= 2147483647:
        raise ValueError(f"Invalid driver revision: {value!r}")
    return value


def build_revision():
    return revision(json.loads((ROOT / "driver/REVISION").read_text()))


def check_policy(loader, wanted):
    def constant(name):
        values = re.findall(rf"^{name}_DRIVER_REVISION=([1-9][0-9]*)$", loader, re.MULTILINE)
        if len(values) != 1:
            raise ValueError(f"Expected one positive integer for {name}_DRIVER_REVISION")
        return revision(int(values[0]))

    minimum = constant("MINIMUM")
    preferred = constant("PREFERRED")
    if not minimum <= preferred <= wanted:
        raise ValueError(f"Expected minimum <= preferred <= build, got {minimum}, {preferred}, {wanted}")


def api(path, *args):
    return json.loads(subprocess.check_output(["gh", "api", path, *args]))


def releases():
    pages = api("repos/{owner}/{repo}/releases?per_page=100", "--paginate", "--slurp")
    return {
        item["tag_name"][7:]: item for page in pages for item in page
        if item["tag_name"].startswith("kernel-") and KERNEL.fullmatch(item["tag_name"][7:])
    }


def inspect_release(kernel, release):
    if not release:
        return 0, False, ""
    assets = {asset["name"]: asset for asset in release["assets"]}
    if MANIFEST not in assets:
        return 0, False, ""
    manifest = api(assets[MANIFEST]["url"], "-H", "Accept: application/octet-stream")
    current = revision(manifest.get("driver_revision", 1))
    required = {MODULE, MODULE + ".sha256", MANIFEST, f"arctic-fan-controller-{kernel}.zip"}
    complete = (required <= assets.keys()
                and manifest["target"]["kernelrelease"] == kernel
                and manifest["kernel_source"]["sha256_verified"] is True
                and assets[MODULE]["digest"] == "sha256:" + manifest["module"]["sha256"])
    commit = manifest["commit"]
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError(f"Invalid release commit for {kernel}")
    return current, complete, commit


def needs_build(kernel, release, wanted, manual=False):
    current, complete, commit = inspect_release(kernel, release)
    if current > wanted:
        if manual:
            raise ValueError(f"Refusing to downgrade {kernel} from revision {current} to {wanted}")
        return False, commit
    return manual or not complete or current < wanted, commit


def plan(event, wanted):
    if event == "workflow_dispatch":
        kernel = os.environ["INPUT_KERNELRELEASE"]
        if not KERNEL.fullmatch(kernel):
            raise ValueError(f"Invalid kernel release: {kernel!r}")
        return [kernel]
    published = releases()
    targets = set(published)
    if event == "schedule":
        latest = api("repos/ich777/unraid_kernel/releases/latest")["tag_name"]
        if not KERNEL.fullmatch(latest):
            raise ValueError(f"Invalid upstream kernel release: {latest!r}")
        targets.add(latest)
    blocked = {line.strip() for line in (ROOT / "kernel-blacklist.txt").read_text().splitlines()}
    result = []
    for kernel in sorted(targets - blocked):
        release = published.get(kernel)
        if release and (release["draft"] or release["prerelease"]):
            continue
        try:
            build, _ = needs_build(kernel, release, wanted)
        except (ValueError, KeyError, TypeError, subprocess.CalledProcessError):
            # Recheck under the per-kernel lock. One unavailable manifest must
            # not prevent the remaining kernels from being built.
            print(f"::warning::Could not inspect {kernel}; retrying in its job", file=sys.stderr)
            build = True
        if build:
            result.append(kernel)
    return result


def main():
    wanted = build_revision()
    check_policy((ROOT / "plugin/usr/local/sbin/arctic-fan-controller-loader").read_text(), wanted)
    if sys.argv[1] == "check":
        print(f"Loader policy valid for build revision {wanted}")
        return
    event = os.environ["GITHUB_EVENT_NAME"]
    if sys.argv[1] == "plan":
        print("kernels=" + json.dumps(plan(event, wanted), separators=(",", ":")))
        print(f"revision={wanted}")
    elif sys.argv[1] == "resolve":
        kernel = os.environ["INPUT_KERNELRELEASE"]
        release = releases().get(kernel)
        if release and (release["draft"] or release["prerelease"]) and event != "workflow_dispatch":
            print("skip=true")
            return
        build, commit = needs_build(kernel, release, wanted, event == "workflow_dispatch")
        print(f"skip={'false' if build else 'true'}")
        print("previous_commit=" + commit)
    else:
        sys.exit("Expected check, plan or resolve")


if __name__ == "__main__":
    main()
