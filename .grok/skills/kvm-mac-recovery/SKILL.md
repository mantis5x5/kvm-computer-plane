---
name: kvm-mac-recovery
description: Drive a locked Mac through GLKVM HDMI+HID computer-use tools to enter Recovery, erase, and reinstall macOS. Use when the user asks to reinstall, reformat, recover, or wipe a locked-out Mac on the Comet KVM, or runs /kvm-mac-recovery.
---

# Mac recovery via GLKVM computer use

The Mac is locked. There is no SSH and no in-band agent. Use the `kvm-computer` MCP tools (screenshot / click / type / key hold). Do not Playwright the KVM web UI.

Current KVM: `192.0.2.10` (alias `192.0.2.11`). Target os_hint is `mac`. ATX is unwired.

## Loop

1. `kvm_status` — need HID online. `streamer_offline` is OK; `computer_screenshot` wakes the encoder.
2. `computer_screenshot` and `read_file` the returned path.
3. One input. Screenshot again. Stop if the screen is a password, Apple ID, or Erase confirm you have not been asked to click.

## Identify the Mac

- Intel login / EFI: Command+R or Option+Command+R can enter Recovery.
- Apple Silicon startup options: USB Cmd+R will not work. ATX is unwired, so a human must hold the physical power button. Watch HDMI while they do it.

## Intel Recovery (HID)

1. `computer_key_hold` keys `["MetaLeft","KeyR"]` without `hold_ms` (stay down).
2. Ask the user to power-cycle, or wait if the Mac reboots itself.
3. Keep holding 10–20s. `computer_screenshot` until Recovery or a spinning globe.
4. `computer_key_release`.
5. Internet Recovery uses `["AltLeft","MetaLeft","KeyR"]` instead.

If the boot picker ignores the absolute pointer, `kvm_hid_mode` with `usb_rel`, then retry.

## Wipe

Only after Recovery is visible:

1. Open Disk Utility from the screenshot.
2. View → Show All Devices. Select the physical disk, not a volume guess.
3. Erase (APFS, GUID). Screenshot the confirm dialog. Click Erase only then.
4. Reinstall macOS from Recovery. Do not upload an installer ISO to the Comet.
5. Stop at Setup Assistant.

## Don't

- Store KVM or Apple passwords in files
- Complete Apple ID setup unless asked
- Leave keys held; `computer_key_release` or wait for the 25s watchdog
- Trust ATX power/LED on this GLKVM
