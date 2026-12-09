Import("env")

import os
import sys

scripts_dir = os.path.join(env.subst("$PROJECT_DIR"), "../arduino-ros/platformio_scripts")
sys.path.insert(0, os.path.normpath(scripts_dir))

from flag_normalizer import normalize_compiler_flags
from micro_ros_cache_guard import check_micro_ros_cache
from SCons.Script import COMMAND_LINE_TARGETS

original_process_project_deps = env.ProcessProjectDeps


def process_project_deps_with_normalized_flags(environment):
    normalize_compiler_flags(environment)
    if "clean_microros" not in COMMAND_LINE_TARGETS:
        sdk = environment.PioPlatform().get_package_dir(
            "framework-arduinoespressif32-esp32-libs"
        )
        if sdk:
            check_micro_ros_cache(
                environment.subst("$PROJECT_LIBDEPS_DIR"),
                environment.subst("$PIOENV"), sdk,
            )
    return original_process_project_deps()


env.AddMethod(process_project_deps_with_normalized_flags, "ProcessProjectDeps")
