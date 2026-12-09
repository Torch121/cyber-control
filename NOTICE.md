# Notices

## Unofficial software

Cyber Control is an independent, community project. It is **not** affiliated
with, endorsed by, sponsored by, approved by, or supported by INPHIC
(英菲克), BYKC, or any of their subsidiaries, affiliates, or partners.

All product names, model names, trademarks, and trade names mentioned here,
including INPHIC and BYKC, belong to their respective owners. They are used
only to identify the hardware this software works with.

## Origin and credit

The HID protocol code in `cyber_control/device.py` is derived from
**open-inphic-driver** by the Open INPHIC contributors, MIT license:
https://github.com/BruceZhang1993/open-inphic-driver

Changes made here: translated to English, firmware upgrade code removed on
purpose, device discovery split out, new Qt Widgets interface with English and
Arabic, new packaging. The original copyright and license text is kept in
`LICENSE`. The original project's notice follows.

> The protocol descriptions were obtained by independently observing USB/HID
> traffic and by analysing the vendor's publicly distributed Windows
> application for interoperability purposes. They are not official
> documentation, and they may be incomplete or wrong.

## No vendor binaries

No vendor application, installer, firmware image, or other binary is
included in this repository, in the .deb package or in the AppImage.

## No firmware flashing

Firmware upgrades are not part of this app. Flashing can permanently damage a
mouse, so that feature was removed. Use the vendor's own tool for firmware.

## No warranty

This software is provided "as is", without warranty of any kind. The authors
are not liable for any damage to hardware, data, or warranty caused by its use.
See `LICENSE`.
