"""Build an independent, platform-specific wheel with its own Rattle worker."""

import os
import platform
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel
from setuptools.command.build_py import build_py

MODULE = "rattle_tripy"
REV = "3237c1496bb7566637d2bacf51c67d8c984d4e56"


class LinuxWheel(bdist_wheel):
    def finalize_options(self):
        super().finalize_options()
        self.root_is_pure = False

    def get_tag(self):
        return "py3", "none", "linux_x86_64"


class BuildWorker(build_py):
    def run(self):
        super().run()
        if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
            raise RuntimeError("This worker targets Linux x86-64 with AVX2")
        runner = shutil.which("rattle-run")
        if not runner:
            raise RuntimeError(
                "Install the pinned Rattle compiler described in README.md"
            )
        home = Path(os.getenv("RATTLE_HOME", Path(runner).resolve().parents[1]))
        if (home / "UPSTREAM_COMMIT").read_text().strip() != REV:
            raise RuntimeError("Unexpected Rattle revision")
        dest = Path(self.build_lib).resolve() / ("_" + MODULE + "_data")
        dest.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as tmp:
            crate = Path(tmp)
            (crate / "src").mkdir()
            (crate / "proofs").mkdir()
            shutil.copyfile("main.rt", crate / "src/main.rt")
            (crate / "proofs/Lib.antt").write_text(
                "pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic\n"
            )
            subprocess.run(
                [
                    runner,
                    "--name",
                    MODULE,
                    "--proved",
                    "--release",
                    "--threads",
                    "4",
                    "--build-only",
                    "-o",
                    str(dest / "worker"),
                    str(crate),
                ],
                check=True,
                env={**os.environ, "XDG_CACHE_HOME": str(crate / "cache")},
            )
        notices = home / "notices/rattle"
        shutil.copy2(home / "NOTICE", dest / "UPSTREAM-NOTICE")
        for file in ("LICENSE", "NOTICE"):
            shutil.copy2(notices / file, dest / file)
        shutil.copytree(notices / "library", dest / "library", dirs_exist_ok=True)


setup(cmdclass={"bdist_wheel": LinuxWheel, "build_py": BuildWorker})
