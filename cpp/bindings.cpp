#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "bm25.hpp"
#include "text.hpp"

namespace py = pybind11;

PYBIND11_MODULE(_keyword, module) {
    module.doc() = "Text normalisation and BM25 for Arabic and English.";
    module.def("normalise", &keyword::normalise, py::arg("text"));
    module.def("tokenise", &keyword::tokenise, py::arg("text"), py::kw_only(), py::arg("stem"));
    py::class_<keyword::Bm25>(module, "Bm25")
        .def(py::init<const std::vector<std::string>&, double, double, bool>(), py::arg("texts"),
             py::kw_only(), py::arg("k1"), py::arg("b"), py::arg("stem"))
        .def("scores", &keyword::Bm25::scores, py::arg("question"));
}
