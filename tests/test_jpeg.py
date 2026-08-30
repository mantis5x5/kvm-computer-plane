from kvm_computer_plane.jpeg import jpeg_dimensions, stub_jpeg


def test_stub_dimensions():
    data = stub_jpeg(1920, 1080)
    assert jpeg_dimensions(data) == (1920, 1080)


def test_non_jpeg():
    assert jpeg_dimensions(b"not-an-image") is None
