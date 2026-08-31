# kvm-computer-plane

CUA-shaped control plane for a GL.iNet GLKVM. Agents see `computer_screenshot` / `computer_click` / `computer_type` / `computer_key_hold` instead of a raw KVM CLI.

Built against a GL.iNet Comet attached to a locked Mac; the first job was Recovery → erase → reinstall, stopping at Setup Assistant. Used as the driver library by [kvm-automation](https://github.com/mantis5x5/kvm-automation), which owns the agent-facing product.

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
cd kvm-computer-plane
PYTHONPATH=src python3 -m kvm_computer_plane status
PYTHONPATH=src python3 -m kvm_computer_plane screenshot
```

`python3 -m kvm_computer_plane` with no args is the MCP stdio server.

## Known GLKVM facts (this unit)

- HID keyboard/mouse online; mouse absolute `usb`; `usb_rel` available
- ATX `enabled=false` — no remote power button (Apple Silicon recovery needs a human)
- Snapshots 503 until a WebSocket client wakes the on-demand encoder; this package does that
- MSD has a Ubuntu ISO staged and is disconnected
