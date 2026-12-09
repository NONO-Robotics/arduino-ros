"""Detect the observed stale ESP32 micro-ROS library clock ABI."""

from pathlib import Path


def check_micro_ros_cache(libdeps_dir, environment, framework_libraries):
    """Reject cached micro-ROS builds missing the current ESP32 SDK headers."""
    library = Path(libdeps_dir) / environment / "micro_ros_platformio"
    archive = library / "libmicroros" / "libmicroros.a"
    cache = library / "build" / "mcu" / "build" / "microxrcedds_client" / "CMakeCache.txt"
    instructions = "Run 'pio run -t clean_microros' and rebuild."
    if not cache.exists():
        if archive.exists():
            raise RuntimeError("Cannot verify the cached micro-ROS library. " + instructions)
        return
    flags = next((line for line in cache.read_text().splitlines()
                  if line.startswith("CMAKE_C_FLAGS:STRING=")), "")
    expected_headers = str(Path(framework_libraries) / "flags" / "includes")
    if expected_headers not in flags:
        raise RuntimeError(
            "The cached micro-ROS library was built without the current ESP32 SDK headers. "
            "Its clock ABI may be incompatible. " + instructions
        )
