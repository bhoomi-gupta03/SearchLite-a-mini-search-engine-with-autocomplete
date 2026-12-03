"""Loads the C++ engine if built, otherwise the Python fallback."""
try:
    from searchlite_engine import SearchEngine  # compiled via pybind11
    BACKEND = "cpp"
except ImportError:  # pragma: no cover
    from .engine_py import SearchEngine
    BACKEND = "python"

__all__ = ["SearchEngine", "BACKEND"]
