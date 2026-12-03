"""Bounded geometry predicate for the owned Details header GUI test."""

def narrow_geometry_ok(viewport, headers, wide_date_left):
    # Headers are content-sized buttons, not stretched column cells. Adjacent
    # starting edges and the viewport end give the visible cell budgets.
    name, kind, size, date = headers
    return (name.left >= viewport.left-2 and
            kind.left-name.left >= 96 and
            size.left-kind.left >= 76 and
            date.left-size.left >= 45 and
            viewport.right-date.left >= 90 and
            date.right <= viewport.right+2 and
            all(button.right > button.left for button in headers) and
            date.left < wide_date_left-8)
