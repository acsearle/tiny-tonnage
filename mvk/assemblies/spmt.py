"""Self-propelled modular transporter (SPMT) assemblies: A.SPMT.Module = deck platform on its pendulum axles."""
from math import tan, atan, radians, degrees
from mvk.core import assembly, STD, sock
from mvk.parts.chassis import platform_spmt
from mvk.parts.wheels import axle_spmt, spmt_drop_range


@assembly("SPMT.Module", show=[{}, dict(lines=6), dict(lines=4, steer_angle=35.0, steer='turn')])
def spmt_module(b, lines=4, steer_angle=0.0, steer='crab', deck_z=STD["SPMT_DECK_Z"]):
    """One SPMT module (Scheuerle / Goldhofer / Kamag class): P.Platform.SPMT standing on two P.Axle.SPMT
    pendulum units per axle line (4-line or 6-line modules are the standard building blocks; they couple
    end to end and side by side).
    ORIGIN: on the GROUND under the centre of the deck.
    Extent: x +-lines*0.7 (+0.07 coupling lugs), y +-STD SPMT_W/2 (1.215), z 0 .. deck_z (1.5).
    Params: lines (axle lines, 2-8; 4 and 6 are the real modules); steer_angle (degrees, + = left);
    steer = 'crab' (every unit turned by steer_angle: diagonal / sideways travel) | 'turn' (every unit
    points at right angles to a common turning centre abreast of the module middle, on the left for a
    positive angle: steer_angle is the angle of the first axle line on the centreline, the inner units
    turn more and the outer ones less, front and rear lines opposite); deck_z = deck height above ground (ride height; the axle drop
    is derived from the platform's pad sockets and clamped to the axle's stroke: 1.25 .. 1.76).
    Sockets: deck (deck-top centre = where a load's origin goes), front / rear (end coupling faces at
    deck level; 'rear' is rotated 180 deg so that P.PowerPack.SPMT or another module's front attaches on
    either end), side_l / side_r (deck edge centres), axle_first / axle_last (ground under the first /
    last axle line)."""
    if steer not in ('crab', 'turn'):
        raise ValueError("SPMT.Module steer must be 'crab' or 'turn'")
    lines = max(1, int(lines))
    plat = platform_spmt(lines=lines)
    pad_z = sock(plat, "axle_1_l").z
    lo, hi = spmt_drop_range()
    drop = max(lo, min(hi, deck_z + pad_z))
    deck_z = drop - pad_z
    p = b.add(plat, at=(0, 0, deck_z), name="platform")
    # deck panels and edge beams in the machine colour, hazard ends on the edges
    W, hl = STD["SPMT_W"], sock(plat, "front").x
    m = b.buf()
    for sy in (1, -1):
        m.box((2 * hl - 0.2, W / 2 - 0.42, 0.012), at=(0, sy * (W / 4 - 0.12), deck_z), origin='b')
        m.box((2 * hl - 0.02, 0.02, 0.17), at=(0, sy * (W / 2 + 0.005), deck_z - 0.21), origin='b')
        for sx in (1, -1):
            for k in range(3):
                m.box((0.14, 0.02, 0.17), at=(sx * (hl - 0.15 - 0.28 * k), sy * (W / 2 + 0.012), deck_z - 0.21), origin='b', mat="trim")
    b.commit("dress", m)
    x_first = sock(plat, "axle_1_l").x
    R = 0.0                                   # 'turn': lateral distance of the turning centre (+ = left)
    if steer == 'turn' and abs(steer_angle) > 0.5 and abs(x_first) > 1e-6:
        R = x_first / tan(radians(max(-60.0, min(60.0, steer_angle))))
        y_in = abs(sock(plat, "axle_1_l").y) + 0.75
        R = max(y_in, abs(R)) * (1 if R > 0 else -1)
    for i in range(1, lines + 1):
        x = sock(plat, f"axle_{i}_l").x
        for side in ("l", "r"):
            ang = steer_angle
            if steer == 'turn':
                ang = degrees(atan(x / (R - sock(plat, f"axle_{i}_{side}").y))) if R else 0.0
            ax = axle_spmt(drop=round(drop, 3), steer_angle=float(round(ang)))
            b.attach(ax, to=p, socket=f"axle_{i}_{side}", name=f"axle_{i}_{side}")
    W = STD["SPMT_W"]
    b.socket("deck", at=(0, 0, deck_z))
    b.socket("front", at=(sock(plat, "front").x, 0, deck_z))
    b.socket("rear", at=(sock(plat, "rear").x, 0, deck_z), rot=(0, 0, 180))
    b.socket("side_l", at=(0, W / 2, deck_z))
    b.socket("side_r", at=(0, -W / 2, deck_z))
    b.socket("axle_first", at=(x_first, 0, 0))
    b.socket("axle_last", at=(-x_first, 0, 0))
