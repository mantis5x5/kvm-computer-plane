from pathlib import Path

from kvm_computer_plane.audit import AuditLog
from kvm_computer_plane.fake import FakeComputer
from kvm_computer_plane.mcp_server import McpServer
from kvm_computer_plane.registry import Target
from kvm_computer_plane.session import PlaneSession


def _session(tmp_path: Path, read_only: bool = False) -> PlaneSession:
    computer = FakeComputer(tmp_path / "shots")
    target = Target(
        id="fake",
        host="127.0.0.1",
        label="fake",
        backend="fake",
        os_hint="mac",
        user="admin",
        aliases=(),
        keymap="en-us",
        snapshot_dir=tmp_path / "shots",
    )
    return PlaneSession(
        computer,
        target,
        read_only=read_only,
        audit=AuditLog(tmp_path / "audit.jsonl"),
    )


def test_observe_act_verify(tmp_path: Path) -> None:
    session = _session(tmp_path)
    before = session.screenshot()
    assert Path(before.path).is_file()
    after = session.click(100, 200)
    assert after.width == 1280
    fake = session.computer
    assert ("click", 100, 200, "left") in fake.events


def test_read_only_blocks_input(tmp_path: Path) -> None:
    session = _session(tmp_path, read_only=True)
    try:
        session.keypress(["Enter"])
        raise AssertionError("expected ReadOnlyError")
    except Exception as exc:
        assert "READ_ONLY" in str(exc) or "blocked" in str(exc)


def test_move_norm(tmp_path: Path) -> None:
    session = _session(tmp_path)
    result = session.move_norm(0.5, 0.25)
    assert result == {"ok": True, "x": 0.5, "y": 0.25}
    fake = session.computer
    assert ("move_norm", 0.5, 0.25) in fake.events


def test_move_norm_rejects_out_of_range(tmp_path: Path) -> None:
    session = _session(tmp_path)
    try:
        session.move_norm(2.0, 0.5)
        raise AssertionError("expected KvmPlaneError")
    except Exception as exc:
        assert "0.0-1.0" in str(exc)


def test_click_and_scroll_norm(tmp_path: Path) -> None:
    session = _session(tmp_path)
    fake = session.computer
    fake.click_norm(0.5, 0.5, "left", 2)
    fake.scroll_norm(0.5, 0.5, 0, -3)
    assert ("click_norm", 0.5, 0.5, "left", 2) in fake.events
    assert ("scroll_norm", 0.5, 0.5, 0, -3) in fake.events
    assert fake.screen_size() == (1280, 800)


def test_screenshot_defaults_full_res(tmp_path: Path) -> None:
    session = _session(tmp_path)
    session.screenshot()
    fake = session.computer
    assert ("screenshot", False, fake.events[-1][2]) == fake.events[-1]


def test_key_hold_and_release(tmp_path: Path) -> None:
    session = _session(tmp_path)
    session.key_hold(["MetaLeft", "KeyR"], hold_ms=10)
    fake = session.computer
    kinds = [e[0] for e in fake.events]
    assert "key_hold" in kinds
    assert "key_release" in kinds


def test_mcp_lists_computer_tools(tmp_path: Path) -> None:
    server = McpServer(_session(tmp_path))
    reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {tool["name"] for tool in reply["result"]["tools"]}
    assert "computer_screenshot" in names
    assert "computer_key_hold" in names
    assert "kvm_status" in names


def test_mcp_screenshot_tool(tmp_path: Path) -> None:
    server = McpServer(_session(tmp_path))
    reply = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "computer_screenshot", "arguments": {}},
        }
    )
    text = reply["result"]["content"][0]["text"]
    assert "path" in text
    assert "read_file" in text
