from pathlib import Path

from kvm_computer_plane.registry import find_target, load_registry


def test_load_example_registry() -> None:
    path = Path(__file__).resolve().parents[1] / "examples" / "registry.toml"
    targets = load_registry(path)
    target = find_target(targets, "192.0.2.11")
    assert target.host == "192.0.2.10"
    assert target.os_hint == "mac"
