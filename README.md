# ARCTIC Fan Controller for Unraid

Provide Linux `hwmon` support for the **ARCTIC Fan Controller (ACFAN00351A)** on Unraid systems whose kernel does not yet include the upstream driver.

This project builds the unmodified upstream Linux `arctic_fan_controller` driver as an external module for supported Unraid kernels. The Unraid plugin downloads, verifies, caches, and loads the matching module from GitHub Releases.

---

# Installation

## Install the plugin

In the Unraid web interface, navigate to:

```text
Plugins
→ Install Plugin
```

Paste the following URL into the **Install Plugin** field:

```text
https://github.com/cnrd/arctic-fan-controller-unraid/raw/refs/heads/main/arctic-fan-controller.plg
```

Then click **Install**.

The plugin automatically:

- Detects the exact running kernel using `uname -r`
- Checks whether Unraid already provides a native `arctic_fan_controller`
- Downloads the matching external module if required
- Verifies:
  - SHA256 checksum
  - Build manifest
  - Module metadata
  - Vermagic
  - HID alias
- Caches the verified module on the flash drive
- Loads the module

No manual compilation is required.

If no matching module has been published for the running kernel, the plugin safely leaves the driver unloaded.

---

# Updating Unraid

Nothing special is required.

After every reboot the plugin automatically:

1. Detects the current kernel.
2. Prefers the native kernel driver if available.
3. Otherwise looks for a cached module matching the exact kernel.
4. Downloads and verifies the matching release if necessary.
5. Loads the verified module.

The plugin checks the cached **driver revision** on boot, plugin update, and
manual retry. A verified cache at or above the preferred revision works offline
without contacting GitHub. If the driver is already running, the plugin stages
an update for the next reboot and leaves fan control uninterrupted.

The plugin **never**:

- loads a module built for another kernel
- ignores vermagic
- skips checksum verification
- force-loads an incompatible module

---

# What this project is

This project provides:

- the pinned upstream Linux kernel driver and a separate compatibility header for older kernels
- automated per-kernel builds
- GitHub Releases
- automatic Unraid integration
- standard Linux `hwmon` support

---

# What this project is **not**

This project does **not** provide:

- fan curves
- HDD temperature control
- CPU temperature control
- automatic PWM policies
- a replacement for IPMI fan control
- a userspace fan controller

It only provides the kernel driver.

Any userspace software can then use the standard Linux `hwmon` interface exposed by the driver.

---

# Validation

An earlier build was tested with the plugin and physical controller on Unraid 7.3.2
(`6.18.38-Unraid`). Validation covered exact release download, integrity checks,
cache installation, module load and unload, USB HID binding, `hwmon` creation,
RPM input, initial PWM state reporting, and PWM writes at 40% and 100%.

CI compile-checks every published kernel-specific module. Release manifests
report compile-only verification because hardware testing is not repeated for
every build artifact.

---

# Supported Hardware

Current target:

- **ARCTIC Fan Controller**
- Model: **ACFAN00351A**

The driver exposes the controller through the standard Linux `hwmon` subsystem.

Exposed interface:

```
fan1_input ... fan10_input
pwm1       ... pwm10
```

HID alias:

```
hid:b0003g*v00003904p0000F001
```

## PWM behavior

The current upstream driver initializes its cached PWM values to the controller's
40% factory default (`102` out of `255`) at probe and after a USB reset on resume.
Loading the driver does not set fan speeds. If you reload it without resetting
the controller, the cached values may differ from the actual settings. Each PWM
write sends all ten channels, so the first write can set untouched channels to
40%. Reapply your desired settings for all channels after a reload.

---

# Architecture

```
                  Linux upstream
                         │
                         ▼
       driver/arctic_fan_controller.c
                         │
          Build with driver/compat.h
                         │
                         ▼
             GitHub Actions CI
                         │
                         ▼
      Kernel-specific GitHub Releases
                         │
                         ▼
              Unraid Plugin
                         │
                         ▼
       Exact verified kernel module
                         │
                         ▼
              Linux hwmon subsystem
```

The project intentionally separates:

- upstream driver
- kernel API compatibility definitions in `driver/compat.h`
- build system
- release pipeline
- Unraid integration

---

# Repository Layout

```
.
├── driver/
│   ├── arctic_fan_controller.c
│   ├── compat.h
│   └── Makefile
│
├── plugin/
│   ├── plugin files
│   └── loader scripts
│
├── scripts/
│   ├── fetch-kernel.sh
│   ├── prepare-kernel.sh
│   ├── build-module.sh
│   └── verify-module.sh
│
├── .github/
│   └── workflows/
│
├── arctic-fan-controller.plg
│
└── README.md
```

---

# Build System

GitHub Actions automatically builds the module for supported Unraid kernels.
Changing `driver/REVISION` on `main` queues rebuilds of outdated published
kernel releases. Every six hours the workflow also checks the latest Unraid
kernel and retries incomplete or outdated releases. Automatic builds skip
blacklisted kernels and require a verified source archive.

For every build the workflow:

1. Determines the target kernel.
2. Downloads the matching prepared kernel build tree.
3. Verifies kernel source integrity.
4. Checks the vendored driver byte-for-byte against the pinned upstream source.
5. Builds the external module.
6. Verifies:
   - module metadata
   - architecture
   - vermagic
   - USB alias
7. Records the upstream commit, source checksum, and module checksum.
8. Publishes a GitHub Release.

Releases are keyed by the exact kernel release:

```
kernel-6.18.38-Unraid
```

---

# Release Contents

Each release contains:

- `arctic_fan_controller.ko`
- `arctic_fan_controller.ko.sha256`
- `build-manifest.json`
- `arctic-fan-controller-<kernel>.zip`

The ZIP additionally contains build logs, verification outputs, and source
metadata. `applied-patches.json` is an empty array for unpatched builds.

---

# Build Manifest

Each release includes a machine-readable manifest describing:

- project commit
- GitHub Actions run
- build runner
- target kernel
- `driver_revision` (older manifests without this field count as revision 1)
- kernel source
- kernel source verification
- upstream driver commit
- applied driver patches, if any in older releases
- module name
- module SHA256
- compile-time and runtime verification status

Vermagic, architecture, aliases, undefined symbols, and other compile-time
checks are included as separate verification outputs in the release ZIP. This
allows every published module to be traced back to the exact source and build
inputs.

---

# Plugin Behaviour

The plugin prefers the native driver. For external modules it accepts only the
**exact** kernel reported by `uname -r`. The current loader prefers driver
revision **2** and accepts revision **1** as the minimum.

| State | Action |
|---|---|
| Verified cache meets the preferred revision | Use it without a download. |
| Verified cache meets only the minimum | Try to upgrade. If the download fails verification or is unavailable, warn and use the verified cache. |
| Missing, invalid or below-minimum cache | Require a verified download meeting the minimum before loading. |
| Module already loaded | Update the cache if needed. Never unload or replace the running driver. |

The loader verifies replacement files on flash before switching caches.
It never downgrades a verified cache. A module below the minimum cannot be
loaded again, even offline. To retry before rebooting, run
`/usr/local/sbin/arctic-fan-controller-loader`.

---

# Native Driver Transition

This repository exists only until Unraid ships the upstream Linux driver.

When that happens the plugin will simply detect the native module and use it instead of downloading an external one.

No migration should be required.

---

# Upstream Source

Pinned upstream driver:

Repository:

```
https://github.com/torvalds/linux
```

Source:

```
drivers/hwmon/arctic_fan_controller.c
```

Pinned commit:

```
db9426a9f9b3eab410ed3b67026a0156011146b4
```

The driver source matches this commit exactly. Check `build-manifest.json`
for the upstream commit used by a particular kernel release.

---

# Roadmap

- Broader community testing
- Retire external module releases after supported Unraid kernels include the
  driver natively

---

# License

The upstream driver is available under GPL-2.0-or-later or BSD-2-Clause.

Project-specific scripts, build automation and plugin infrastructure are licensed separately as defined by this repository.
