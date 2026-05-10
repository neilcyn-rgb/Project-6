from phase_zero.core.dime_fil import DimeFilElement, assign


def test_assign_subcategory_only() -> None:
    elements = assign("FONOP", "")
    assert DimeFilElement.MILITARY in elements
    assert DimeFilElement.INFORMATION in elements
    assert DimeFilElement.DIPLOMATIC in elements


def test_assign_keyword_trigger_adds_elements() -> None:
    elements = assign("STRATEGIC_MESSAGING", "Treasury imposed sanctions on a designated entity")
    # keyword trigger for "sanctions" + "designated entity" adds E/F/LE
    assert DimeFilElement.ECONOMIC in elements
    assert DimeFilElement.FINANCIAL in elements
    assert DimeFilElement.LAW_ENFORCEMENT in elements


def test_assign_unknown_subcategory_returns_empty_or_keywords() -> None:
    # unknown subcategory but cyber keyword still triggers
    elements = assign("__not_a_real_subcat__", "ransomware intrusion attempt detected")
    assert DimeFilElement.INTELLIGENCE in elements
    assert DimeFilElement.INFORMATION in elements
