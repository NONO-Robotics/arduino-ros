Import("env")

import os
import sys

scripts_dir = os.path.join(env.subst("$PROJECT_DIR"), "../arduino-ros/platformio_scripts")
sys.path.insert(0, os.path.normpath(scripts_dir))

from flag_normalizer import normalize_compiler_flags

original_process_project_deps = env.ProcessProjectDeps


def process_project_deps_with_normalized_flags(environment):
    normalize_compiler_flags(environment)
    return original_process_project_deps()


env.AddMethod(process_project_deps_with_normalized_flags, "ProcessProjectDeps")
