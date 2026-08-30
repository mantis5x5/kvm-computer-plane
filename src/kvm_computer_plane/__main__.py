from __future__ import annotations

import argparse
import json
import sys

from .mcp_server import main as mcp_main
from .session import PlaneSession


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"mcp", "--stdio"}:
        mcp_main()
        return 0
    parser = argparse.ArgumentParser(prog="kvm-plane")
    parser.add_argument("--target")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p_shot = sub.add_parser("screenshot")
    p_shot.add_argument("--preview", action="store_true")
    p_type = sub.add_parser("type")
    p_type.add_argument("text")
    p_key = sub.add_parser("keypress")
    p_key.add_argument("keys", nargs="+")
    p_hold = sub.add_parser("key-hold")
    p_hold.add_argument("keys", nargs="+")
    p_hold.add_argument("--hold-ms", type=int)
    sub.add_parser("key-release")
    p_hid = sub.add_parser("hid-mode")
    p_hid.add_argument("mouse_output")
    p_atx = sub.add_parser("atx")
    p_atx.add_argument("action")
    p_atx.add_argument("--confirm", action="store_true")
    args = parser.parse_args(argv)
    session = PlaneSession.from_env(args.target)
    try:
        if args.cmd == "status":
            _print(session.status())
        elif args.cmd == "screenshot":
            _print(session.screenshot(preview=args.preview).__dict__)
        elif args.cmd == "type":
            _print(session.type_text(args.text).__dict__)
        elif args.cmd == "keypress":
            _print(session.keypress(args.keys).__dict__)
        elif args.cmd == "key-hold":
            _print(session.key_hold(args.keys, hold_ms=args.hold_ms))
        elif args.cmd == "key-release":
            _print(session.key_release().__dict__)
        elif args.cmd == "hid-mode":
            _print(session.hid_mode(args.mouse_output))
        elif args.cmd == "atx":
            _print(session.atx(args.action, confirm=args.confirm))
        else:
            raise SystemExit(2)
    finally:
        session.computer.close()
    return 0


def _print(value: object) -> None:
    print(json.dumps(value, indent=2, default=str))


if __name__ == "__main__":
    raise SystemExit(main())
