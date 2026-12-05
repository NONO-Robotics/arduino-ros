import os
import tempfile
import unittest

from platformio_scripts.flag_normalizer import normalize_compiler_flags


class FakePlatform:
    def __init__(self, package_dir):
        self.package_dir = package_dir

    def get_package_dir(self, name):
        return self.package_dir


class FakeEnvironment(dict):
    def __init__(self, *args, package_dir=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.package_dir = package_dir

    def Flatten(self, values):
        flattened = []
        for value in values:
            if isinstance(value, (list, tuple)):
                flattened.extend(self.Flatten(value))
            else:
                flattened.append(value)
        return flattened

    def Replace(self, **values):
        self.update(values)

    def AppendUnique(self, **values):
        for name, additions in values.items():
            existing = self.setdefault(name, [])
            existing.extend(value for value in additions if value not in existing)

    def BoardConfig(self):
        return {"build": {"flash_mode": "dio"}}

    def GetProjectOption(self, name):
        return None

    def PioPlatform(self):
        return FakePlatform(self.package_dir)


class PlatformioFlagNormalizerTests(unittest.TestCase):
    def test_normalizes_nested_compiler_flags(self):
        with tempfile.TemporaryDirectory() as package_dir:
            environment = FakeEnvironment(
                CFLAGS=[["-std=gnu99", "-DVALUE=1"]],
                CCFLAGS=["-Wall"],
                CXXFLAGS=[["-fno-rtti"]],
                package_dir=package_dir,
            )

            normalize_compiler_flags(environment)

            self.assertEqual(environment["CFLAGS"], ["-std=gnu99", "-DVALUE=1"])
            self.assertEqual(environment["CCFLAGS"][0], "-Wall")
            self.assertEqual(environment["CXXFLAGS"], ["-fno-rtti"])

    def test_adds_sdkconfig_include_for_selected_flash_mode(self):
        with tempfile.TemporaryDirectory() as package_dir:
            environment = FakeEnvironment(
                CFLAGS=[],
                CCFLAGS=[],
                CXXFLAGS=[],
                package_dir=package_dir,
            )

            normalize_compiler_flags(environment)

            expected_include = os.path.join(
                package_dir, "dio_qspi", "include"
            )
            self.assertIn(f"-I{expected_include}", environment["CCFLAGS"])


if __name__ == "__main__":
    unittest.main()
