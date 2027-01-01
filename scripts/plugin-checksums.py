#!/usr/bin/env python3
"""Verify the plugin's install scripts against the checkout, or refresh their hashes."""

import argparse
import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "arctic-fan-controller.plg"
RAW_URL = "https://raw.githubusercontent.com/cnrd/arctic-fan-controller-unraid/main"
SCRIPTS = (
    "/usr/local/sbin/arctic-fan-controller-loader",
    "/etc/rc.d/rc.arctic-fan-controller",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="refresh stale SHA256 values")
    args = parser.parse_args()

    xml = MANIFEST.read_text(encoding="utf-8")
    plugin = ET.fromstring(xml)
    stale = False
    for name in SCRIPTS:
        entries = plugin.findall(f"FILE[@Name='{name}']")
        if len(entries) != 1 or entries[0].get("Method") != "install":
            sys.exit(f"Expected exactly one install entry for {name}")
        entry = entries[0]
        path = f"plugin{name}"
        if len(entry.findall("URL")) != 1 or entry.findtext("URL") != f"{RAW_URL}/{path}":
            sys.exit(f"Unexpected download URL for {name}")
        if len(entry.findall("SHA256")) != 1 or not entry.findtext("SHA256"):
            sys.exit(f"Expected exactly one SHA256 for {name}")
        expected = entry.findtext("SHA256")
        actual = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        if actual == expected:
            print(f"OK: {path}")
            continue

        stale = True
        print(f"{path}: manifest has {expected}, computed {actual}")
        if args.update:
            # Preserve the XML entities, CDATA scripts and formatting verbatim.
            tag = f"<SHA256>{expected}</SHA256>"
            if xml.count(tag) != 1:
                sys.exit(f"Cannot uniquely replace the SHA256 for {name}")
            xml = xml.replace(tag, f"<SHA256>{actual}</SHA256>")

    if stale:
        if not args.update:
            sys.exit("Run python3 scripts/plugin-checksums.py --update and commit the .plg change.")
        MANIFEST.write_text(xml, encoding="utf-8")


if __name__ == "__main__":
    main()
