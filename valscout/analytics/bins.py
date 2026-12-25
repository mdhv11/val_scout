from __future__ import annotations

from math import sqrt

HEX_SIZE = 0.035


def hex_bin(u: float, v: float, size: float = HEX_SIZE) -> tuple[int, int, float, float]:
    """Return the axial coordinates and centre of the hex covering a minimap point."""
    qf = (sqrt(3.0) / 3.0 * u - 1.0 / 3.0 * v) / size
    rf = (2.0 / 3.0 * v) / size
    xf, zf, yf = qf, rf, -qf - rf
    rx, ry, rz = round(xf), round(yf), round(zf)
    x_diff, y_diff, z_diff = abs(rx - xf), abs(ry - yf), abs(rz - zf)
    if x_diff > y_diff and x_diff > z_diff:
        rx = -ry - rz
    elif y_diff > z_diff:
        ry = -rx - rz
    else:
        rz = -rx - ry
    q, r = rx, rz
    center_u = size * sqrt(3.0) * (q + r / 2.0)
    center_v = size * 1.5 * r
    return q, r, center_u, center_v
