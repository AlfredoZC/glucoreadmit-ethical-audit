"""LaTeX -> OMML (Word equation) via latex2mathml + Office's MML2OMML.XSL."""
from __future__ import annotations

from pathlib import Path

from latex2mathml.converter import convert
from lxml import etree

XSL_PATH = Path(__file__).resolve().parent / "omml" / "MML2OMML.XSL"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

_transform: etree.XSLT | None = None


def _xslt() -> etree.XSLT:
    global _transform
    if _transform is None:
        _transform = etree.XSLT(etree.parse(str(XSL_PATH)))
    return _transform


def latex_to_omml(latex: str) -> etree._Element:
    """Return a `m:oMath` element for the LaTeX formula."""
    mathml = etree.fromstring(convert(latex).encode("utf-8"))
    result = _xslt()(mathml).getroot()
    if etree.QName(result).localname == "oMathPara":
        result = result.find(f"{{{M_NS}}}oMath")
    _attach_nary_operands(result)
    return result


_OPERATORS = ("+", "-", "−", "=", ",", "<", ">", "±")


def _attach_nary_operands(root: etree._Element) -> None:
    """MML2OMML leaves the operand of sum/integral as a sibling, which Word shows as an empty box.

    Move the sibling that follows an empty-operand m:nary into its m:e (unless it starts with an operator).
    """
    for nary in root.iter(f"{{{M_NS}}}nary"):
        e = nary.find(f"{{{M_NS}}}e")
        nxt = nary.getnext()
        if e is None or len(e) or nxt is None:
            continue
        if etree.QName(nxt).localname == "r" and "".join(nxt.itertext()).lstrip().startswith(_OPERATORS):
            continue
        e.append(nxt)
