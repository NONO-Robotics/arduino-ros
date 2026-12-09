import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'platformio_scripts'))
from micro_ros_cache_guard import check_micro_ros_cache


def test_reject_old_and_unknown_cached_micro_ros_libraries(tmp_path):
    sdk = tmp_path / 'sdk'
    root = tmp_path / 'env/micro_ros_platformio'
    archive = root / 'libmicroros/libmicroros.a'
    archive.parent.mkdir(parents=True)
    archive.touch()
    with pytest.raises(RuntimeError, match='Cannot verify'):
        check_micro_ros_cache(tmp_path, 'env', sdk)

    cache = root / 'build/mcu/build/microxrcedds_client/CMakeCache.txt'
    cache.parent.mkdir(parents=True)
    cache.write_text('CMAKE_C_FLAGS:STRING=-std=gnu99\n')
    with pytest.raises(RuntimeError, match='clock ABI'):
        check_micro_ros_cache(tmp_path, 'env', sdk)
    archive.unlink()
    with pytest.raises(RuntimeError, match='clock ABI'):
        check_micro_ros_cache(tmp_path, 'env', sdk)
    archive.touch()
    cache.write_text(f'CMAKE_C_FLAGS:STRING=@{sdk}/flags/includes\n')
    check_micro_ros_cache(tmp_path, 'env', sdk)


def test_new_build_needs_no_cache(tmp_path):
    check_micro_ros_cache(tmp_path, 'env', tmp_path / 'sdk')
