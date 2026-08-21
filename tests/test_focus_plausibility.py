import pytest

from infrastructure.camera_picamera2 import _is_plausible_focus
from settings import settings


@pytest.fixture(autouse=True)
def minimum_distance():
    original = settings.lens_position_min_distance_meters
    settings.lens_position_min_distance_meters = 0.8
    yield
    settings.lens_position_min_distance_meters = original


@pytest.mark.parametrize("dioptres", [0.0, 0.25, 0.4, 1.25])
def test_accepts_distances_a_parking_camera_can_have(dioptres):
    assert _is_plausible_focus(dioptres) is True


@pytest.mark.parametrize("dioptres", [4.488, 4.172, 2.0])
def test_rejects_focus_locked_on_something_right_in_front_of_the_lens(dioptres):
    # 4,488 dioptrias (~22 cm) foi a medida real quando o autofoco travou na
    # parede lateral com a vaga vazia.
    assert _is_plausible_focus(dioptres) is False
