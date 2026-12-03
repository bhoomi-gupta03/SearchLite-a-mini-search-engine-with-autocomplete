from pybind11.setup_helpers import Pybind11Extension, build_ext
from setuptools import setup

setup(
    name="searchlite_engine",
    version="0.1.0",
    ext_modules=[
        Pybind11Extension(
            "searchlite_engine",
            ["src/bindings.cpp"],
            include_dirs=["include"],
            cxx_std=17,
        )
    ],
    cmdclass={"build_ext": build_ext},
)
