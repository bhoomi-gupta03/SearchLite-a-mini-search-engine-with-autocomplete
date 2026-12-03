#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "searchlite.hpp"

namespace py = pybind11;

PYBIND11_MODULE(searchlite_engine, m) {
    m.doc() = "SearchLite C++ engine (trie + inverted index + TF-IDF + LRU cache)";
    py::class_<sl::SearchEngine>(m, "SearchEngine")
        .def(py::init<size_t>(), py::arg("cache_size") = 256)
        .def("add_document", &sl::SearchEngine::add_document)
        .def("remove_document", &sl::SearchEngine::remove_document)
        .def("search", &sl::SearchEngine::search, py::arg("query"), py::arg("k") = 10)
        .def("suggest", &sl::SearchEngine::suggest, py::arg("prefix"), py::arg("k") = 8)
        .def("doc_count", &sl::SearchEngine::doc_count)
        .def("cache_size", &sl::SearchEngine::cache_size);
}
