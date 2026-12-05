import os


def normalize_compiler_flags(environment):
    for name in ("CFLAGS", "CCFLAGS", "CXXFLAGS"):
        if name in environment:
            environment.Replace(**{name: environment.Flatten(environment[name])})

    flash_mode = (
        environment.GetProjectOption("board_build.flash_mode")
        or environment.BoardConfig().get("build", {}).get("flash_mode")
    )
    if not flash_mode:
        raise RuntimeError("The selected board does not define a flash mode")

    framework_libraries = environment.PioPlatform().get_package_dir(
        "framework-arduinoespressif32-esp32-libs"
    )
    if not framework_libraries:
        raise RuntimeError("The Arduino ESP32 framework libraries are unavailable")

    sdkconfig_include = os.path.join(
        framework_libraries, f"{flash_mode}_qspi", "include"
    )
    environment.AppendUnique(CCFLAGS=[f"-I{sdkconfig_include}"])
