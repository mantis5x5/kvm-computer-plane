# kvm-computer-plane

CUA-shaped control plane for a GL.iNet GLKVM. Agents see `computer_screenshot` / `computer_click` / `computer_type` / `computer_key_hold` instead of a raw KVM CLI.

v1 target: the Comet currently at **192.0.2.10** (was 192.0.2.11) attached to a locked Mac. First job is Recovery → erase → reinstall. Stop at Setup Assistant.

## Password

Never commit it. Use one of:

```bash
export KVM_PLANE_PASSWORD='…'
# or
export KVM_PLANE_PASSWORD_FILE="$HOME/.config/kvm-computer-plane/password"
chmod 600 "$KVM_PLANE_PASSWORD_FILE"
```

## CLI

```bash
cd /home/user/Projects/kvm-computer-plane
PYTHONPATH=src python3 -m kvm_computer_plane status
PYTHONPATH=src python3 -m kvm_computer_plane screenshot
```

`python3 -m kvm_computer_plane` with no args is the MCP stdio server.

## Known GLKVM facts (this unit)

- HID keyboard/mouse online; mouse absolute `usb`; `usb_rel` available
- ATX `enabled=false` — no remote power button (Apple Silicon recovery needs a human)
- Snapshots 503 until a WebSocket client wakes the on-demand encoder; this package does that
- MSD has a Ubuntu ISO staged and is disconnected
