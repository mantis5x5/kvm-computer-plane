from kvm_computer_plane.mapping import map_pixel_to_abs


def test_corners():
    assert map_pixel_to_abs(0, 0, 1920, 1080) == (-32768, -32768)
    assert map_pixel_to_abs(1919, 1079, 1920, 1080) == (32767, 32767)


def test_center():
    x, y = map_pixel_to_abs(960, 540, 1920, 1080)
    assert abs(x) < 50
    assert abs(y) < 50
