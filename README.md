# Cyber Control

An unofficial settings app for the **INPHIC Cyber** mouse on Linux. English and Arabic (right to left), dark and light theme.

Not made, endorsed or supported by INPHIC. Built on the MIT licensed
[open-inphic-driver](https://github.com/BruceZhang1993/open-inphic-driver) by the Open INPHIC contributors. See `NOTICE.md`.

## Screenshots

![Dashboard](docs/screenshots/dashboard-dark.png)

![DPI steps](docs/screenshots/dpi-dark.png)

![Performance](docs/screenshots/performance-dark.png)

![Lighting](docs/screenshots/lighting-dark.png)

![Power](docs/screenshots/power-dark.png)

![Settings](docs/screenshots/settings-dark.png)

![Light theme](docs/screenshots/dashboard-light.png)

![Arabic, right to left](docs/screenshots/dpi-arabic-rtl.png)

## What it does

- Dashboard: model, connection (USB, 2.4G, Bluetooth), battery, firmware, profile, current DPI.
- DPI steps: slider per step, add and remove steps, pick the active step.
- Performance: profile 1 to 4, polling rate (USB and 2.4G), lift-off height, advanced switches.
- Lighting: effect, brightness, speed.
- Power: sleep timers for 2.4G mode.
- Detects plug and unplug by itself. Bluetooth mode is shown but cannot be configured.
- Every write is read back from the mouse. If it does not match, the old value is restored and you see an error.
- No firmware upgrade. That feature was left out on purpose, it can brick a mouse.

## Install

Debian, Ubuntu, Mint (the .deb installs the udev rule for you):

    sudo apt install ./cyber-control_1.1.0_all.deb

AppImage (any distro):

    chmod +x Cyber_Control-1.1.0-x86_64.AppImage
    ./Cyber_Control-1.1.0-x86_64.AppImage

With the AppImage, open Settings, press **Fix permissions** once and enter your password. That installs the udev rule.
If the mouse still shows "No access", unplug it and plug it in again.

## Udev rule

    SUBSYSTEM=="hidraw", ATTRS{idVendor}=="32c2", TAG+="uaccess", MODE="0660"

The .deb puts it in `/lib/udev/rules.d/70-cyber-control.rules`. The Fix permissions button writes the same rule to
`/etc/udev/rules.d/71-cyber-control.rules` using `pkexec`. If that is not enough on your system, the app offers a
less strict rule (`MODE="0666"`, any local user may configure the mouse).

## Build

    bash packaging/build-all.sh        # .deb and AppImage into dist/
    python3 -m cyber_control --mock usb     # try the UI with a fake mouse, nothing touches hardware

Run from source: `pip install PyQt6` then `python3 -m cyber_control`.

## Tested

The protocol code is unchanged from upstream except for English messages and removed firmware code. The UI is tested with
a mocked mouse. Not every INPHIC model is verified, this app targets the Cyber (wired USB `32c2:0024`, 2.4G receiver `32c2:0027`).

## Custom RGB (research, read only so far)

The live lighting command only has an effect number (0 to 8 known), direction, brightness, speed and a 3 bit colour index.
Per-level and steady-on RGB colours are stored in the mouse's Flash config area. This app does not write Flash.
To check the layout on your mouse first, run (read only, nothing is written):

    cyber-control probe-lighting           # live lighting state only
    cyber-control probe-lighting --flash   # also reads the 256 byte config area and shows the RGB values

## Design (1.1.0)

Flat interface with one teal accent, no gradients, dark and light themes, English and Arabic (right to left). Changes are staged and only written when you press Apply; errors show inline and keep your edits. The read-only `probe-lighting` command is still included.
