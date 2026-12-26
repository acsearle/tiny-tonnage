"""Chassis, frames and under-body parts (no wheels / axles: those are P.Axle.* etc).

Road truck parts share the TRUCK ORIGIN convention: centreline, x=0 at the FRONT AXLE, z=0 at the TOP of
the chassis rails (STD FRAME_TOP above ground).
Semi-trailer frames share the TRAILER ORIGIN convention: the kingpin; z=0 is the underside of the upper
coupler plate, which rests on the fifth wheel at STD FIFTH_WHEEL_Z above ground; the frame runs to -X.
Frame-side accessories (fuel tank, battery box, air tanks, exhaust) share the SIDE-MOUNT convention:
y=0 is the OUTER FACE of the left chassis rail, z=0 the rail top, the part hangs towards +Y; use
scale=(1,-1,1) for the right-hand side.
"""
from math import sin, cos, radians, pi
from mvk.core import part, STD

FW = STD["FRAME_W"]
FH = STD["FRAME_H"]
FTOP = STD["FRAME_TOP"]
K_Z = STD["FIFTH_WHEEL_Z"]            # ground -> trailer origin
AXLE_DZ_TRUCK = STD["ROAD_AXLE_Z"] - FTOP
AXLE_DZ_TRAILER = STD["ROAD_AXLE_Z"] - K_Z
LANDING_H = 0.85                      # landing gear mount height above ground on all trailers


# ------------------------------------------------------------------------------------------------
# private helpers
# ------------------------------------------------------------------------------------------------
def _girder(m, top, bot, y, w, web=None, fl=0.03, mat="body"):
    """Plate girder in a vertical X-Z plane at lateral position y.  top / bot are polylines [(x,z)..]
    both running in the same x direction.  web=None -> solid box section of width w, otherwise an
    I-section: web of that thickness plus flanges of width w."""
    poly = list(top) + list(bot)[::-1]
    if web is None or web >= w:
        m.extrude(poly, w, plane='XZ', at=(0, y, 0), mat=mat)
        return
    m.extrude(poly, web, plane='XZ', at=(0, y, 0), mat=mat)
    for line, s in ((top, -1), (bot, 1)):
        for (x0, z0), (x1, z1) in zip(line[:-1], line[1:]):
            m.beam((x0, y, z0 + s * fl / 2), (x1, y, z1 + s * fl / 2), w, fl, mat=mat)


def _cchannel(m, x0, x1, y_out, depth, flange=0.08, t=0.03, mat="body"):
    """C-channel rail along X, web at y_out (outer face), flanges pointing to the centreline, top at z=0."""
    s = 1 if y_out > 0 else -1
    a, f = y_out, y_out - s * flange
    w = y_out - s * t
    prof = [(a, 0), (a, -depth), (f, -depth), (f, -depth + t), (w, -depth + t), (w, -t), (f, -t), (f, 0)]
    m.extrude(prof, x1 - x0, plane='YZ', at=(x0, 0, 0), center=False, mat=mat)


def _underrun(m, x, bar_z, top_z, width=2.4, hanger_y=0.39, lights=True):
    """Rear underrun bar: rear face at x, bar centre at bar_z, hangers up to top_z at y=+-hanger_y."""
    xb = x - 0.06
    m.box((0.12, width, 0.12), at=(xb, 0, bar_z), mat="metal")
    for s in (1, -1):
        y = s * hanger_y
        m.beam((xb, y, top_z), (xb, y, bar_z), 0.08, 0.10, mat="body", up=(1, 0, 0))
        m.beam((xb + 0.02, y, bar_z + 0.03), (xb + 0.5, y, top_z - 0.03), 0.06, 0.06, mat="body")
        if lights:
            m.box((0.07, 0.42, 0.14), at=(xb - 0.02, s * (width / 2 - 0.26), bar_z + 0.15), mat="accent")
            m.box((0.05, 0.05, 0.10), at=(xb, s * (width / 2 - 0.26), bar_z + 0.05), mat="body")
    if lights:
        m.box((0.03, 0.52, 0.12), at=(x - 0.135, 0, bar_z), mat="body")        # number plate


def _seq(a, b, step):
    """Evenly spaced positions strictly between a and b with roughly `step` pitch."""
    n = max(0, int(round(abs(b - a) / step)) - 1)
    return [a + (b - a) * (i + 1) / (n + 1) for i in range(n)]


# ------------------------------------------------------------------------------------------------
# road truck chassis
# ------------------------------------------------------------------------------------------------
@part("Chassis.Truck", show=[{}, dict(length=6.2, wheelbase=3.7, rear_axles=2), dict(length=9.6, rear_axles=2)])
def chassis_truck(b, length=8.0, front_overhang=1.4, wheelbase=None, engine=True, rear_axles=1, cab_back=-0.34):
    """Heavy truck ladder frame: two C-channel rails (STD FRAME_W outside, FRAME_H deep) with cross
    members, front bumper-mount plate, engine + radiator + gearbox lump between the rails at the front
    and a prop shaft back to the (first) rear axle; spring-hanger hints at the axle positions.
    ORIGIN (truck origin): centreline, x=0 at the FRONT AXLE, z=0 at the TOP of the rails (mount at
    z=STD FRAME_TOP above ground).  Extent: nominal x from +front_overhang to front_overhang-length (the
    rails and mount plate stop 0.50 m short of front_overhang so that they hide behind any cab's own
    grille / bumper), y +-0.43 (hangers +-0.50), z 0 .. -0.28 (engine sump to -0.56, radiator/engine top to
    +0.38: hidden inside any cab).
    Params: length (overall frame), front_overhang (front axle -> nominal frame front / bumper line),
    wheelbase (front axle -> centre of rear axle / bogie; None = length-front_overhang-1.9), engine
    (False = bare ladder), rear_axles (1 = single, 2 = tandem at STD TANDEM_SPACING about the bogie
    centre, with trunnion bracket and inter-axle shaft), cab_back (x of the back wall of the cab that
    will be fitted: -0.34 Cabover day cab, -0.94 Cabover(sleeper=0.6), -2.2 Conventional; it only
    positions the exhaust_* and body sockets).
    Sockets: cab (origin), front (nominal frame front at x=front_overhang, for P.Bumper.Front), rear
    (frame tail, for P.Underrun.Rear), axle_front, axle_rear (bogie centre), axle_rear_1 [, axle_rear_2]
    (the individual rear axles, front to rear) - all at axle-centre height z=-0.50, fifth_wheel (frame
    top, 0.3 ahead of the bogie centre), body (frame top at x=cab_back-0.60 = front of a body mounted
    behind the cab and its exhaust stack), tank_l / tank_r (rail outer face at frame top; x = centre of a
    1.2 m tank placed directly behind the front tyre / exhaust stack: -1.64 by default, or the middle
    of the gap to the first rear tyre if that gap is shorter), exhaust_l / exhaust_r
    (rail outer face, x=cab_back-0.30) - SIDE-MOUNT convention, mirror the *_r ones with
    scale=(1,-1,1)."""
    x1 = front_overhang
    xrail = x1 - 0.50
    x0 = front_overhang - length
    if wheelbase is None:
        wheelbase = length - front_overhang - 1.9
    wheelbase = max(2.4, min(wheelbase, length - front_overhang - 0.6))
    xr = -wheelbase
    ts = STD["TANDEM_SPACING"]
    tandem = int(rear_axles) >= 2
    axles = [xr + ts / 2, xr - ts / 2] if tandem else [xr]
    m = b.buf()
    _cchannel(m, x0, xrail, FW / 2, FH)
    _cchannel(m, x0, xrail, -FW / 2, FH)
    cw = FW - 0.05
    # front bumper-mount plate
    m.box((0.05, 0.90, 0.30), at=(xrail + 0.025, 0, -0.17), mat="metal")
    # tail cross member
    m.box((0.10, cw, FH - 0.04), at=(x0 + 0.05, 0, -FH / 2))
    eng_end = -1.6 if engine else xrail - 0.5
    xs = [eng_end] + _seq(eng_end, x0 + 0.05, 1.15)
    for x in xs:
        if any(abs(x - xa) < 0.32 for xa in axles):       # keep the differentials clear
            continue
        m.box((0.09, cw, 0.16), at=(x, 0, -FH / 2))
    # spring hanger hints at the axle positions
    hang = [-0.62, 0.62] + ([xr - ts / 2 - 0.55, xr + ts / 2 + 0.55] if tandem else [xr - 0.62, xr + 0.62])
    for x in hang:
        for s in (1, -1):
            m.box((0.12, 0.07, 0.16), at=(x, s * (FW / 2 + 0.035), -FH - 0.02), mat="metal")
    if tandem:      # centre trunnion bracket + inter-axle shaft
        for s in (1, -1):
            m.extrude([(-0.17, -FH + 0.04), (0.17, -FH + 0.04), (0.08, -FH - 0.26), (-0.08, -FH - 0.26)], 0.10,
                      plane='XZ', at=(xr, s * (FW / 2 + 0.05), 0), mat="metal")
        m.tube((xr, -FW / 2 - 0.08, -FH - 0.18), (xr, FW / 2 + 0.08, -FH - 0.18), 0.05, mat="dark", segs=6)
        m.tube((axles[0] - 0.30, 0, AXLE_DZ_TRUCK), (axles[1] + 0.38, 0, AXLE_DZ_TRUCK), 0.04, mat="dark", segs=6)
    if engine:
        ex1 = min(0.85, xrail - 0.28)
        # radiator + fan shroud (0.68 wide: fits between the rail flanges)
        m.box((0.14, 0.68, 0.86), at=(ex1 + 0.16, 0, -0.05), mat="dark")
        m.cyl(0.30, 0.10, axis='X', at=(ex1 + 0.04, 0, -0.02), mat="metal", segs=10)
        # engine block (tapered rocker cover on top), sump behind the axle
        m.box((ex1 + 0.55, 0.56, 0.52), at=((ex1 - 0.55) / 2, 0, -0.42), origin='b', mat="metal")
        m.box((ex1 + 0.45, 0.42, 0.24), at=((ex1 - 0.55) / 2, 0, 0.10), origin='b', mat="metal",
              taper=(0.92, 0.7))
        m.box((0.42, 0.40, 0.14), at=(-0.33, 0, -0.56), origin='b', mat="dark")
        # turbo / air intake lump above the right rail
        m.cyl(0.10, 0.26, axis='X', at=(0.1, -0.30, 0.17), mat="dark", segs=8)
        # bell housing + gearbox
        m.cyl(0.29, 0.16, axis='X', at=(-0.63, 0, -0.18), mat="metal", segs=10)
        m.cyl(0.25, 0.80, axis='X', at=(-1.11, 0, -0.18), mat="metal", segs=10, r2=0.19)
        # prop shaft with centre bearing, ending at the first rear axle's input flange
        ps0 = (-1.51, 0, -0.20)
        ps1 = (axles[0] + 0.38, 0, AXLE_DZ_TRUCK)
        if ps0[0] - ps1[0] > 0.2:
            mid = tuple((a + c) / 2 for a, c in zip(ps0, ps1))
            m.tube(ps0, ps1, 0.05, mat="dark", segs=6)
            if ps0[0] - ps1[0] > 2.4:
                m.box((0.10, cw, 0.08), at=(mid[0], 0, mid[2] + 0.10))
                m.cyl(0.09, 0.10, axis='X', at=mid, mat="metal", segs=8)
    b.commit("frame", m)
    b.socket("cab", at=(0, 0, 0))
    b.socket("front", at=(x1, 0, 0))
    b.socket("rear", at=(x0, 0, 0))
    b.socket("axle_front", at=(0, 0, AXLE_DZ_TRUCK))
    b.socket("axle_rear", at=(xr, 0, AXLE_DZ_TRUCK))
    for i, xa in enumerate(axles):
        b.socket(f"axle_rear_{i + 1}", at=(xa, 0, AXLE_DZ_TRUCK))
    b.socket("fifth_wheel", at=(xr + 0.3, 0, 0))
    b.socket("body", at=(cab_back - 0.60, 0, 0))
    t_front = min(-0.6, cab_back - 0.55)          # behind the front tyre and the exhaust stack
    t_rear = axles[0] + 0.6                       # ahead of the first rear tyre
    tx = max((t_front + t_rear) / 2, t_front - 0.75)
    b.socket("tank_l", at=(tx, FW / 2, 0))
    b.socket("tank_r", at=(tx, -FW / 2, 0))
    b.socket("exhaust_l", at=(cab_back - 0.30, FW / 2, 0))
    b.socket("exhaust_r", at=(cab_back - 0.30, -FW / 2, 0))


@part("FifthWheel")
def fifth_wheel(b):
    """Fifth-wheel coupling: base plate, two pedestals and the greased top plate with rear V throat.
    ORIGIN: kingpin lock centre on the UNDERSIDE (sits on the chassis rail top); +X = vehicle front, the
    throat opens to -X.  Extent: x -0.50..0.46, y +-0.47, z 0 .. 0.23 (= STD FIFTH_WHEEL_Z - FRAME_TOP).
    Sockets: kingpin (top face centre, where a trailer's kingpin origin lands)."""
    h = K_Z - FTOP
    m = b.buf()
    m.box((0.92, FW + 0.06, 0.03), at=(0, 0, 0), origin='b', mat="metal")
    for s in (1, -1):
        m.extrude([(-0.27, 0.03), (0.27, 0.03), (0.09, h - 0.05), (-0.09, h - 0.05)], 0.09, plane='XZ',
                  at=(0, s * 0.36, 0), mat="body")
        m.box((0.92, 0.07, 0.05), at=(0, s * 0.36, 0.03), origin='b', mat="metal")
    plate = [(-0.44, 0.47), (-0.50, 0.40), (-0.50, 0.15), (-0.06, 0.045), (-0.06, -0.045), (-0.50, -0.15),
             (-0.50, -0.40), (-0.44, -0.47), (0.16, -0.47), (0.37, -0.33), (0.46, -0.12), (0.46, 0.12),
             (0.37, 0.33), (0.16, 0.47)]
    m.extrude(plate, 0.05, plane='XY', at=(0, 0, h - 0.05), center=False, mat="dark")
    m.tube((0.0, -0.36, h - 0.08), (0.0, 0.36, h - 0.08), 0.035, mat="metal", segs=6)
    # release handle
    m.tube((0.12, 0.40, h - 0.07), (0.12, 0.62, h - 0.07), 0.015, mat="metal", segs=4)
    b.commit("coupling", m)
    b.socket("kingpin", at=(0, 0, h))


# ------------------------------------------------------------------------------------------------
# frame-side accessories (SIDE-MOUNT convention)
# ------------------------------------------------------------------------------------------------
@part("Tank.Fuel", show=[{}, dict(length=1.8, d=0.7, shape='rect')])
def tank_fuel(b, length=1.2, d=0.65, shape='round', step=True):
    """Truck side fuel tank with two straps, frame brackets, filler cap and a step tread.
    ORIGIN (side-mount): y=0 at the OUTER FACE of the left chassis rail, z=0 at the rail top, x at the
    tank's mid length.  Hangs towards +Y (mirror with scale=(1,-1,1) for the right side).
    Extent: x +-length/2, y 0 .. d+0.10 (+0.1 step), z +0.02 .. -(d+0.03).
    Params: length, d (diameter, or height of the 'rect' section), shape 'round' | 'rect' (rounded
    rectangle 0.9*d wide), step (tread on the outer shoulder).  Sockets: none."""
    r = d / 2
    cy, cz = 0.08 + r, -0.03 - r
    m = b.buf()
    if shape == 'rect':
        hw = 0.45 * d
        cy = 0.08 + hw
        c = 0.10
        sec = [(-hw + c, -r), (hw - c, -r), (hw, -r + c), (hw, r - c), (hw - c, r), (-hw + c, r),
               (-hw, r - c), (-hw, -r + c)]
        m.extrude(sec, length, plane='YZ', at=(0, cy, cz), mat="metal")
        for sx in (-1, 1):
            m.extrude([(u * 1.03, v * 1.03) for u, v in sec], 0.06, plane='YZ',
                      at=(sx * length * 0.3, cy, cz), mat="dark")
        ow = hw
    else:
        e = min(0.06, length * 0.1)
        m.lathe([(0, -length / 2), (r * 0.82, -length / 2), (r, -length / 2 + e), (r, length / 2 - e),
                 (r * 0.82, length / 2), (0, length / 2)], axis='X', at=(0, cy, cz), mat="metal", segs=14)
        for sx in (-1, 1):
            m.cyl(r + 0.012, 0.06, axis='X', at=(sx * length * 0.3, cy, cz), mat="dark", segs=14)
        ow = r
    for sx in (-1, 1):       # L brackets from the rail
        x = sx * length * 0.3
        m.box((0.07, 0.08, d * 0.75), at=(x, 0.04, -0.02 - d * 0.375), mat="body")
        m.box((0.07, cy, 0.05), at=(x, cy / 2, cz - r * 0.72), mat="body")
    m.cyl(0.06, 0.06, axis='Z', at=(length * 0.28, cy + ow * 0.45, cz + r * (0.90 if shape != 'rect' else 1.0)),
          mat="dark", segs=8)
    if step:
        sy = cy + ow + 0.02
        m.box((length * 0.6, 0.20, 0.03), at=(-length * 0.1, sy, cz + r * 0.25), mat="dark")
        m.box((length * 0.6, 0.20, 0.03), at=(-length * 0.1, sy, cz - r * 0.55), mat="dark")
        for sx in (-1, 1):
            m.box((0.03, 0.20, r * 0.85), at=(-length * 0.1 + sx * length * 0.3, sy, cz - r * 0.15), mat="dark")
    b.commit("tank", m)


@part("Box.Battery")
def box_battery(b):
    """Truck battery / tool box with lid and two-rung step.
    ORIGIN (side-mount): y=0 at the outer face of the left chassis rail, z=0 at the rail top, x at mid
    length; hangs towards +Y (scale=(1,-1,1) for the right side).
    Extent: x +-0.38, y 0 .. 0.78, z -0.04 .. -0.66.  Sockets: none."""
    m = b.buf()
    m.box((0.72, 0.60, 0.50), at=(0, 0.36, -0.64), origin='b', mat="body")
    m.box((0.76, 0.64, 0.10), at=(0, 0.36, -0.14), origin='b', mat="dark", taper=(0.97, 0.94))
    for sx in (-1, 1):
        m.box((0.06, 0.08, 0.5), at=(sx * 0.25, 0.03, -0.3), mat="body")
        m.box((0.03, 0.12, 0.42), at=(sx * 0.33, 0.72, -0.43), mat="dark")
    for z in (-0.30, -0.60):
        m.box((0.66, 0.12, 0.03), at=(0, 0.72, z), mat="dark")
    b.commit("box", m)


@part("Tank.Air", show=[{}, dict(n=1, length=0.6)])
def tank_air(b, n=2, length=0.9, d=0.28):
    """Brake air reservoirs: n small cylinders stacked on a hanger bracket.
    ORIGIN (side-mount): y=0 at the outer face of the left chassis rail, z=0 at the rail top, x at mid
    length; hangs towards +Y.  Extent: x +-length/2, y 0 .. d+0.07, z -0.05 .. -(0.05+n*(d+0.04)).
    Params: n (1-3 tanks), length, d.  Sockets: none."""
    r = d / 2
    m = b.buf()
    e = min(0.07, length * 0.15)
    zb = 0.0
    for i in range(n):
        cz = -0.05 - r - i * (d + 0.04)
        zb = cz - r
        m.lathe([(0, -length / 2), (r * 0.7, -length / 2 + e * 0.3), (r, -length / 2 + e), (r, length / 2 - e),
                 (r * 0.7, length / 2 - e * 0.3), (0, length / 2)], axis='X', at=(0, 0.06 + r, cz), mat="metal",
                segs=10)
    for sx in (-1, 1):
        m.box((0.05, 0.06, -zb + 0.02), at=(sx * length * 0.3, 0.03, zb / 2), mat="body")
        m.box((0.04, d + 0.02, 0.03), at=(sx * length * 0.3, 0.06 + r, zb - 0.015), mat="body")
    b.commit("tanks", m)


@part("Exhaust.Stack", show=[{}, dict(height=3.1, shield=False)])
def exhaust_stack(b, height=2.6, shield=True):
    """Vertical truck exhaust: inlet pipe coming out from under the frame rail, elbow, muffler can,
    perforated heat shield on the outboard side, stack pipe with a rear-raked tip, and a stay post
    bolted to the rail web.
    ORIGIN (side-mount): y=0 at the outer face of the left chassis rail, z=0 at the rail top; the stack
    centre is at y=+0.24.  Mirror with scale=(1,-1,1) for the right side.  Mount it >= 0.12 m behind the
    cab back wall (the chassis exhaust_* sockets do that).
    Extent: x -0.20..+0.24, y -0.10 (inlet under the rail) .. 0.43, z -0.41 .. height.
    Params: height (tip above rail top; 2.6 = 3.6 m above ground), shield.  Sockets: none."""
    cy = 0.24
    mz0, mz1 = 0.30, min(1.35, height * 0.5)
    zi = -FH - 0.06 - 0.005
    m = b.buf()
    m.pipe([(0.0, -0.10, zi), (0.0, cy, zi), (0.0, cy, mz0)], 0.065, mat="dark", segs=6)
    m.lathe([(0.07, mz0), (0.15, mz0 + 0.06), (0.15, mz1 - 0.06), (0.07, mz1)], axis='Z', at=(0, cy, 0),
            mat="metal", segs=10)
    m.tube((0, cy, mz1), (0, cy, height - 0.14), 0.065, mat="metal", segs=8)
    m.tube((0, cy, height - 0.14), (-0.10, cy, height), 0.065, mat="metal", segs=8)
    if shield:
        m.lathe([(0.185, mz0 - 0.05), (0.185, mz1 + 0.25)], axis='Z', at=(0, cy, 0), rot=(0, 0, 10),
                mat="dark", segs=6, arc=160, caps=False)
    # stay: foot plate on the rail web, post, two clamps
    m.box((0.12, 0.03, 0.18), at=(0.19, 0.015, -0.22), origin='b', mat="metal")
    m.box((0.06, 0.06, mz1 + 0.30), at=(0.19, 0.05, -0.20), origin='b', mat="body")
    for z in (mz0 + 0.12, mz1 - 0.02):
        m.beam((0.19, 0.05, z), (0.0, cy - 0.1, z), 0.05, 0.04, mat="body")
    b.commit("stack", m)


@part("Underrun.Rear", show=[{}])
def underrun_rear(b, width=2.4, drop=0.50, hanger_y=0.39, lights=True):
    """Rear underrun protection bar on two hangers with tail-light boxes and number plate.
    ORIGIN: centre of the frame tail at the rail top (the chassis 'rear' socket); the rear face of the
    bar is flush with x=0, the bracing runs forward (+X) under the rails.
    Extent: x -0.14..+0.45, y +-width/2, z -0.28 .. -(drop+0.06).
    Params: width, drop (bar centre below the rail top: 0.50 puts it 0.52 m above ground on a truck),
    hanger_y (hanger spacing = rail centres), lights.  Sockets: none."""
    m = b.buf()
    _underrun(m, 0.0, -drop, -FH + 0.02, width, hanger_y, lights)
    b.commit("underrun", m)


@part("Bumper.Front")
def bumper_front(b, width=2.5):
    """Plain steel front bumper bar with swept-back corners, lamp pods, top tread and tow pin, on two
    brackets reaching back to the chassis mount plate.  NOTE: both P.Cab.Truck.* cabs already carry
    their own bumper - use this part only on cab-less / special chassis (yard tractors, crane carriers,
    auger or mixer chassis with a set-back cab).
    ORIGIN: the chassis 'front' socket (nominal frame front on the centreline, z=0 at the rail top).
    Extent: x -0.54 (brackets back to the rail ends) ..+0.16, y +-width/2, z -0.64 .. -0.21.  Params: width.  Sockets: none."""
    h = width / 2
    plan = [(-0.06, -h + 0.28), (-0.27, -h + 0.10), (-0.27, -h), (-0.05, -h), (0.12, -h + 0.40), (0.12, h - 0.40),
            (-0.05, h), (-0.27, h), (-0.27, h - 0.10), (-0.06, h - 0.28)]
    m = b.buf()
    m.extrude(plan, 0.40, plane='XY', at=(0, 0, -0.64), center=False, mat="body")
    for s in (1, -1):
        m.box((0.50, 0.09, 0.28), at=(-0.29, s * (FW / 2 - 0.045), -0.38), mat="metal")
        m.box((0.04, 0.34, 0.14), at=(0.125, s * (h - 0.62), -0.44), mat="dark")
    m.box((0.16, 0.9, 0.03), at=(0.03, 0, -0.24), origin='b', mat="dark")
    m.box((0.06, 0.12, 0.12), at=(0.13, 0, -0.52), mat="metal")
    b.commit("bumper", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(0.2, s * (h - 0.62), -0.44), pitch=-4)


# ------------------------------------------------------------------------------------------------
# semi-trailer frames
# ------------------------------------------------------------------------------------------------
def _coupler(m, w=1.0, l=1.1):
    m.box((l, w, 0.025), at=(0.05, 0, 0), origin='b', mat="metal")
    m.cyl(0.05, 0.09, axis='Z', at=(0, 0, -0.045), mat="dark", segs=8)


def _landing_mounts(m, x, y_beam, z_top):
    lz = LANDING_H - K_Z
    for s in (1, -1):
        m.box((0.30, 0.03, z_top - lz), at=(x, s * 0.57, (z_top + lz) / 2), mat="metal")
        m.box((0.30, abs(0.57 - y_beam), 0.04), at=(x, s * (0.57 + y_beam) / 2, lz + 0.02), mat="metal")
    return lz


@part("Chassis.Trailer.Skeletal", show=[{}, dict(gooseneck=False),
                                        dict(length=6.5, kingpin_setback=0.5, rear_overhang=1.9)])
def chassis_trailer_skeletal(b, length=12.4, kingpin_setback=0.8, rear_overhang=2.7, gooseneck=True):
    """Skeletal container chassis: two I-beams, full-width bolsters with twist-lock stubs at the
    20 ft / 40 ft corner positions, cross members, landing-gear mount plates, rear underrun + lights.
    gooseneck=True (40 ft only): the front 3.3 m of the beams is a shallow gooseneck standing 0.12 m
    above the seat plane inside the tunnel of a 40 ft container; seat at STD SKELETAL_DECK_Z.  Carries
    ONE 40 ft box (a 20 ft box has no tunnel).
    gooseneck=False, and every chassis shorter than 12.3 m (20 ft): straight frame; because the seat
    cannot be at coupler level without a tunnel, the whole seat plane is RAISED 0.15 m (container seat
    1.40 m above ground).  At 12.4 m this is the combo chassis for 2 x 20 ft or 1 x 40 ft.
    ORIGIN (trailer origin): the kingpin, centreline, z=0 at the UNDERSIDE of the upper coupler plate
    (rests on the fifth wheel, STD FIFTH_WHEEL_Z above ground).  Frame runs towards -X.
    Extent: x +kingpin_setback .. kingpin_setback-length, y +-1.22, z +0.12 / +0.21 (gooseneck /
    raised twist-locks) .. -0.81.
    Params: length (12.4 = 40 ft, ~6.5 = 20 ft), kingpin_setback (frame front ahead of the kingpin),
    rear_overhang (bogie centre to frame tail), gooseneck.
    The container bay is front-aligned on a 40 ft chassis and tail-aligned on a 20 ft one.
    Sockets: kingpin (origin), bogie (centre of the rear axle group at axle-centre height, z=-0.73),
    deck (container seat plane, front-centre of the bay = the container's front bottom edge; z = 0 with
    gooseneck, +0.15 without), deck_rear (same plane, rear end of the bay), deck_mid (40 ft chassis
    only: centre of the bay; a second 20 ft box has its front 0.038 behind it), landing (landing gear
    top mount, 0.85 above ground), rear (frame tail at beam top).
    Caveat: the towing tractor's frame must end <= 1.6 m behind its bogie centre."""
    xf = kingpin_setback
    tail = xf - length
    xb = tail + rear_overhang
    n20 = 2 if length >= 12.3 else 1
    goose = bool(gooseneck) and n20 == 2
    dz = STD["SKELETAL_DECK_Z"] - K_Z + (0.0 if goose else 0.15)
    bay = min(STD["CONT_L40"] if n20 == 2 else STD["CONT_L20"], length - 0.05)
    xc0 = xf if n20 == 2 else min(xf, tail + bay)       # container front / rear
    xc1 = xc0 - bay
    yb = 0.42
    bt = dz - 0.015                                     # main beam top / bottom
    bb = bt - 0.40
    m = b.buf()
    if goose:
        xg = xf - 3.3
        xn = xg
        top = [(xf, 0.12), (xg, 0.12), (xg - 0.25, bt), (tail, bt)]
        bot = [(xf, 0.0), (xg + 0.55, 0.0), (xg - 0.15, bb), (xb - 1.3, bb), (tail, bb + 0.16)]
        xl = xg - 0.55
        x_main = xg - 0.4
    else:
        xn = -1.5
        top = [(xf, bt), (tail, bt)]
        bot = [(xf, 0.0), (xn, 0.0), (xn - 0.7, bb)]
        if xb - 1.3 < xn - 0.8:
            bot.append((xb - 1.3, bb))
        bot.append((tail, bb + 0.16))
        xl = xn - 0.85
        x_main = xn - 0.8
    for s in (1, -1):
        _girder(m, top, bot, s * yb, 0.14, web=0.03)
    _coupler(m, w=0.98)
    # front face plate + air/electric connector box
    m.box((0.04, 0.98, 0.12 if goose else bt), at=(xf - 0.02, 0, 0), origin='b', mat="body")
    m.box((0.10, 0.36, 0.14), at=(xf + 0.03, 0, 0.0), origin='b', mat="dark")
    # bolsters with twist-lock stubs: (x, length, stub offsets, depth)
    cw = STD["CONT_W"]
    xs = [(xc0 - 0.10, 0.20, (0.0,), 0.10 if goose else 0.15), (xc1 + 0.10, 0.20, (0.0,), 0.15)]
    if n20 == 2:
        xs.append((xc0 - bay / 2, 0.40, (-0.13, 0.13), 0.15))
    for x, bw, offs, dp in xs:
        m.box((bw, cw, dp), at=(x, 0, dz - dp), origin='b', mat="body")
        for o in offs:
            for s in (1, -1):
                m.box((0.10, 0.10, 0.06), at=(x + o, s * (cw / 2 - 0.085), dz), origin='b', mat="metal")
    # cross members between the main beams
    for x in _seq(x_main + 0.6, tail, 1.6) + [tail + 0.06]:
        m.box((0.08, 2 * yb, 0.26), at=(x, 0, bt - 0.17), mat="body")
    for x in _seq(xf, xn, 1.1):
        m.box((0.08, 2 * yb, 0.09), at=(x, 0, (0.12 if goose else bt) - 0.055), mat="body")
    lz = _landing_mounts(m, xl, yb + 0.07, bt - 0.05)
    # suspension hanger hints at the bogie
    for dx in (-STD["TANDEM_SPACING"] / 2 - 0.5, 0.0, STD["TANDEM_SPACING"] / 2 + 0.5):
        for s in (1, -1):
            m.box((0.16, 0.10, 0.22), at=(xb + dx, s * yb, bb - 0.11), mat="metal")
    _underrun(m, tail, STD["ROAD_AXLE_Z"] - 0.02 - K_Z, bb + 0.16, 2.4, yb)
    b.commit("frame", m)
    b.socket("kingpin", at=(0, 0, 0))
    b.socket("bogie", at=(xb, 0, AXLE_DZ_TRAILER))
    b.socket("deck", at=(xc0, 0, dz))
    b.socket("deck_rear", at=(xc1, 0, dz))
    if n20 == 2:
        b.socket("deck_mid", at=(xc0 - bay / 2, 0, dz))
    b.socket("landing", at=(xl, 0, lz))
    b.socket("rear", at=(tail, 0, bt))


@part("Chassis.Trailer.Flat", show=[{}, dict(deck=False), dict(length=9.0, rear_overhang=3.0, headboard=False)])
def chassis_trailer_flat(b, length=13.6, deck=True, kingpin_setback=1.6, rear_overhang=4.3, side_guards=True,
                         headboard=True):
    """Flatbed / platform semi-trailer frame: two I-beams with a shallow neck over the fifth wheel,
    outrigger cross members, side raves with stake pockets, plank deck and a 1.2 m headboard; rear
    underrun with lights, landing-gear mounts and side under-run guard rails.  deck=False leaves the
    bare frame (no planks, raves, outriggers, headboard or guards) for mounting box / tank / tipper
    bodies.
    ORIGIN (trailer origin): the kingpin, centreline, z=0 at the underside of the upper coupler plate
    (STD FIFTH_WHEEL_Z above ground).  Frame runs towards -X.
    Extent: x +kingpin_setback (+0.16 headboard) .. kingpin_setback-length, y +-1.28 (deck) or +-0.59
    (bare), z +0.20 (deck top = STD TRAILER_DECK_Z above ground; headboard to +1.40) .. -0.81.
    Params: length, deck, kingpin_setback (deck front ahead of the kingpin), rear_overhang (bogie centre
    to tail), side_guards, headboard (stands just AHEAD of the deck front, so the load plane keeps its
    full length; ignored when deck=False).
    Sockets: kingpin (origin), bogie (centre of rear axle group at axle height, z=-0.73), deck (front-
    centre of the load plane: z=+0.20 with deck, +0.16 = beam top without), body (same point as deck),
    deck_rear (rear-centre of the load plane), landing (landing gear top mount, 0.85 above ground),
    rear (frame tail at beam top).
    Caveat: the towing tractor's frame must end <= 1.8 m behind its bogie centre."""
    xf = kingpin_setback
    tail = xf - length
    xb = tail + rear_overhang
    W = STD["ROAD_W"]
    dtop = STD["TRAILER_DECK_Z"] - K_Z            # +0.20
    bt = dtop - 0.04
    bb = bt - 0.52
    yb = 0.50
    xn = -1.7
    xl = xn - 1.0
    m = b.buf()
    top = [(xf, bt), (tail, bt)]
    bot = [(xf, 0.0), (xn, 0.0), (xn - 0.7, bb)]
    if xb - 1.6 < xn - 0.8:
        bot.append((xb - 1.6, bb))
    bot.append((tail, bb + 0.22))
    for s in (1, -1):
        _girder(m, top, bot, s * yb, 0.14, web=0.03)
    _coupler(m, w=1.1)
    m.box((0.05, 2 * yb + 0.14, bt), at=(xf - 0.025, 0, 0), origin='b', mat="body")
    m.box((0.10, 0.36, 0.14), at=(xf + 0.03, 0, 0.0), origin='b', mat="dark")
    # cross members between beams
    for x in _seq(xn - 0.7, tail, 1.7) + [tail + 0.05]:
        m.box((0.08, 2 * yb, 0.22), at=(x, 0, bt - 0.15), mat="body")
    if deck:
        for x in _seq(xf, tail, 0.85) + [xf - 0.05, tail + 0.05]:
            m.box((0.07, W - 0.10, 0.10), at=(x, 0, bt - 0.05), mat="body")
        for s in (1, -1):
            m.box((length, 0.06, 0.16), at=((xf + tail) / 2, s * (W / 2 - 0.03), dtop - 0.08), mat="body")
            for x in _seq(xf, tail, 0.75):        # stake pockets
                m.box((0.12, 0.07, 0.17), at=(x, s * (W / 2 - 0.03), dtop - 0.16), origin='b', mat="metal")
        m.box((length - 0.02, W - 0.12, 0.04), at=((xf + tail) / 2, 0, bt), origin='b', mat="dark")
        if headboard:
            m.box((0.06, W, 1.20), at=(xf + 0.03, 0, dtop), origin='b', mat="body")
            m.box((0.10, W, 0.07), at=(xf + 0.05, 0, dtop + 1.13), origin='b', mat="body")
            for s in (1, -1):
                m.box((0.10, 0.10, 1.20 + dtop - 0.02), at=(xf + 0.11, s * (W / 2 - 0.30), 0.02), origin='b',
                      mat="body")
            m.box((0.10, W, 0.14), at=(xf + 0.05, 0, dtop - 0.14), origin='b', mat="body")
        else:
            m.box((0.05, W, 0.05), at=(xf - 0.025, 0, dtop - 0.02), origin='b', mat="body")       # front lip
    lz = _landing_mounts(m, xl, yb + 0.07, bt - 0.10)
    for dx in (-STD["TANDEM_SPACING"] - 0.5, -STD["TANDEM_SPACING"] / 2, STD["TANDEM_SPACING"] / 2,
               STD["TANDEM_SPACING"] + 0.5):
        for s in (1, -1):
            m.box((0.16, 0.10, 0.20), at=(xb + dx, s * yb, bb - 0.10), mat="metal")
    if side_guards and deck:
        g0, g1 = xl - 0.6, xb + STD["TANDEM_SPACING"] + 0.75
        if g0 - g1 > 1.0:
            for s in (1, -1):
                y = s * (W / 2 - 0.06)
                for z in (bb + 0.05, bb - 0.28):
                    m.box((g0 - g1, 0.04, 0.10), at=((g0 + g1) / 2, y, z), mat="metal")
                for x in (g0 - 0.25, (g0 + g1) / 2, g1 + 0.25):
                    m.box((0.06, 0.04, bt - bb + 0.28), at=(x, s * (W / 2 - 0.10), (bt + bb - 0.38) / 2), mat="body")
    _underrun(m, tail, STD["ROAD_AXLE_Z"] - 0.02 - K_Z, bb + 0.22, 2.4, yb)
    b.commit("frame", m)
    lp = dtop if deck else bt
    b.socket("kingpin", at=(0, 0, 0))
    b.socket("bogie", at=(xb, 0, AXLE_DZ_TRAILER))
    b.socket("deck", at=(xf, 0, lp))
    b.socket("body", at=(xf, 0, lp))
    b.socket("deck_rear", at=(tail, 0, lp))
    b.socket("landing", at=(xl, 0, lz))
    b.socket("rear", at=(tail, 0, bt))


@part("Chassis.Trailer.Lowbed", show=[{}, dict(length=12.5, well=5.0, axles=2)])
def chassis_trailer_lowbed(b, length=14.5, well=5.7, kingpin_setback=1.0, well_z=0.60, rear_z=1.20, axles=3):
    """Low-loader (lowboy) semi-trailer: deep gooseneck over the fifth wheel dropping steeply to a low
    well deck for machinery (side beams with outrigger brackets), ramp up to a raised rear deck over
    the bogie (thin plate over the tyres on a centre spine), tail board with lights, two folded ramp
    stubs and an underrun bar.
    ORIGIN (trailer origin): the kingpin, centreline, z=0 at the underside of the gooseneck coupler
    plate (STD FIFTH_WHEEL_Z above ground).  Runs towards -X.
    Layout along x: neck from +kingpin_setback to -2.6 (underside flat at z=0 back to x=-2.3), drop to
    the well start at x=-3.1, well, 0.5 m ramp, rear deck to the tail.
    Extent: x +kingpin_setback .. kingpin_setback-length, y +-1.275, z +0.42 (neck top; ramp stubs
    +0.55) .. -0.87 (0.38 m ground clearance under the well).
    Params: length, well (clear well deck length; clamped so that the rear deck keeps (axles-1)*1.35 +
    1.5 m for the bogie: max = length - kingpin_setback - 3.6 - that), kingpin_setback, well_z / rear_z
    (well and rear deck tops above ground), axles (2 or 3: the size of the bogie the rear deck must
    cover; the axles themselves are separate parts at STD TANDEM_SPACING about the bogie socket).
    Sockets: kingpin (origin), bogie (centre of the rear deck at axle-centre height, z=-0.73), deck
    (front-centre of the well deck top), deck_end (rear-centre of the well deck top), deck_rear (front-
    centre of the rear deck top), landing (between the neck girders at the drop, 0.85 above ground;
    ROTATED 180 deg about Z so that an attached P.LandingGear braces forward under the neck - use
    b.attach, default width 1.3 stands outside the girders), rear (tail at rear-deck top).
    Caveat: the towing tractor's frame must end <= 1.6 m behind its bogie centre."""
    W = STD["ROAD_W"]
    ts = STD["TANDEM_SPACING"]
    xf = kingpin_setback
    tail = xf - length
    axles = max(1, int(axles))
    rear_len = (axles - 1) * ts + 1.5
    x_nb = -2.3                   # end of the flat neck underside (tractor swing clearance)
    x_n = -2.6                    # end of the gooseneck top
    x_w0 = -3.1                   # well start
    well = max(2.0, min(well, length - (xf - x_w0) - 0.5 - rear_len))
    x_w1 = x_w0 - well            # well end
    x_r0 = x_w1 - 0.5             # rear deck start
    zw, zr = well_z - K_Z, rear_z - K_Z
    nt = 0.42
    wd = 0.22                     # well deck depth
    yg = 0.50
    m = b.buf()
    # gooseneck: two deep plate girders + top plate + nose
    for s in (1, -1):
        _girder(m, [(xf, nt - 0.14), (xf - 0.5, nt), (x_n, nt), (x_w0, zw)],
                [(xf, 0.0), (x_nb, 0.0), (x_w0 + 0.15, zw - wd), (x_w0, zw - wd)], s * yg, 0.16)
        # gusset under the neck root (takes the landing-gear brace)
        m.extrude([(x_nb + 0.02, 0.02), (x_nb + 0.34, 0.02), (x_nb + 0.20, -0.45), (x_nb + 0.02, -0.45)], 0.06,
                  plane='XZ', at=(0, s * (yg + 0.05), 0), mat="metal")
    m.box((xf - 0.5 - x_n, 2 * yg + 0.16, 0.04), at=((xf - 0.5 + x_n) / 2, 0, nt - 0.04), origin='b', mat="body")
    m.extrude([(xf, 0.0), (xf, nt - 0.14), (xf - 0.5, nt - 0.005), (xf - 0.5, 0.0)], 2 * yg + 0.16, plane='XZ',
              mat="body")
    for x in _seq(xf - 0.5, x_n, 1.0) + [x_n]:
        m.box((0.10, 2 * yg, nt - 0.06), at=(x, 0, 0.02), origin='b', mat="body")
    _coupler(m, w=1.1)
    m.box((0.10, 0.36, 0.14), at=(xf + 0.03, 0, 0.04), origin='b', mat="dark")
    # well deck: plate, side beams, centre beams, cross members, outrigger brackets
    wl, wc = x_w0 - x_w1, (x_w0 + x_w1) / 2
    yo = W / 2 - 0.10             # outer face of the side beams (brackets take it out to W/2)
    m.box((wl + 0.04, 2 * yo, 0.06), at=(wc, 0, zw - 0.06), origin='b', mat="dark")
    for s in (1, -1):
        m.box((wl + 0.2, 0.14, wd), at=(wc, s * (yo - 0.07), zw - wd), origin='b')
        m.box((wl + 0.2, 0.18, wd - 0.04), at=(wc, s * 0.42, zw - wd), origin='b')
        for x in _seq(x_w0 + 0.3, x_w1 - 0.3, 1.2):
            m.box((0.25, 0.10, 0.15), at=(x, s * (yo + 0.05), zw - 0.15), origin='b', mat="metal")
    for x in _seq(x_w0, x_w1, 1.2):
        m.box((0.10, 2 * yo - 0.1, 0.16), at=(x, 0, zw - wd + 0.02), origin='b')
    m.box((0.14, 2 * yo, wd), at=(x_w0 + 0.03, 0, zw - wd), origin='b')
    # rear deck: ramp, thin plate over the tyres, centre spine between them
    m.extrude([(x_w1, zw), (x_r0, zr), (x_r0, zr - 0.10), (x_w1, zw - wd)], W, plane='XZ', mat="body")
    m.box((x_r0 - tail, W, 0.08), at=((x_r0 + tail) / 2, 0, zr - 0.08), origin='b', mat="dark")
    _girder(m, [(x_r0, zr - 0.08), (tail, zr - 0.08)],
            [(x_r0, zw - wd), (x_r0 - 0.6, zr - 0.50), (tail + 0.5, zr - 0.50), (tail, zr - 0.3)], 0, 0.86)
    xb = (x_r0 + tail) / 2
    for i in range(axles):        # suspension hanger hints either side of the spine
        for s in (1, -1):
            m.box((0.5, 0.08, 0.16), at=(xb + (i - (axles - 1) / 2) * ts, s * 0.47, zr - 0.56), mat="metal")
    # tail: marker board with lights, folded ramp stubs, underrun bar
    m.box((0.05, W - 0.06, 0.16), at=(tail - 0.025, 0, zr - 0.30), origin='b', mat="metal")
    for s in (1, -1):
        m.box((0.04, 0.40, 0.12), at=(tail - 0.06, s * (W / 2 - 0.30), zr - 0.28), origin='b', mat="accent")
        m.box((0.08, 0.50, 0.60), at=(tail + 0.06, s * 0.78, zr), origin='b', mat="metal")
        m.box((0.10, 0.08, 0.22), at=(tail + 0.05, s * 0.39, zr - 0.52), origin='b', mat="body")
    m.box((0.10, W - 0.2, 0.12), at=(tail + 0.05, 0, zr - 0.58), mat="metal")
    b.commit("frame", m)
    lz = LANDING_H - K_Z
    xl = -2.75
    b.socket("kingpin", at=(0, 0, 0))
    b.socket("bogie", at=(xb, 0, AXLE_DZ_TRAILER))
    b.socket("deck", at=(x_w0, 0, zw))
    b.socket("deck_end", at=(x_w1, 0, zw))
    b.socket("deck_rear", at=(x_r0, 0, zr))
    b.socket("landing", at=(xl, 0, lz), rot=(0, 0, 180))
    b.socket("rear", at=(tail, 0, zr))


@part("LandingGear", show=[{}, dict(extended=False)])
def landing_gear(b, height=LANDING_H, extended=True, width=1.3):
    """Semi-trailer landing gear: pair of telescopic legs with sand shoes, cross shaft, horizontal and
    diagonal braces, gearbox and crank handle on the right (kerb, -Y) side.
    ORIGIN: top mount, on the centreline between the two legs (bolts to the trailer 'landing' socket).
    Extent: x -0.65..+0.15, y +-(width/2+0.2), z +0.22 (leg housings rise beside the frame beams) ..
    -height (extended) or -height+0.30 (retracted, for a coupled trailer).
    Params: height (mount height above ground), extended, width (leg centre spacing).  Sockets: none."""
    lift = 0.0 if extended else 0.30
    zo = -height * 0.52            # bottom of the outer housing
    zf = -height + lift
    m = b.buf()
    y = width / 2
    m.box((0.13, 0.13, 0.22 - zo), at=(0, y, zo), origin='b', mat="body")
    m.box((0.09, 0.09, zo - zf), at=(0, y, zf), origin='b', mat="metal")
    m.box((0.30, 0.26, 0.035), at=(0, y, zf), origin='b', mat="dark", taper=(0.8, 0.8))
    m.beam((0, y, zo + 0.06), (-0.62, y - 0.08, -0.02), 0.05, 0.05, mat="body")
    m.mirrored('Y')
    m.tube((0, -y, -0.10), (0, y, -0.10), 0.025, mat="metal", segs=6)
    m.beam((0.0, -y, zo + 0.08), (0.0, y, zo + 0.08), 0.05, 0.06, mat="body")
    m.beam((0.0, -y, zo + 0.10), (0.0, 0.0, -0.06), 0.04, 0.04, mat="body", up=(1, 0, 0))
    m.beam((0.0, y, zo + 0.10), (0.0, 0.0, -0.06), 0.04, 0.04, mat="body", up=(1, 0, 0))
    m.box((0.12, 0.10, 0.16), at=(0, -y - 0.11, -0.10), mat="metal")
    m.pipe([(0, -y - 0.16, -0.10), (0, -y - 0.2, -0.10), (0, -y - 0.2, -0.32), (0, -y - 0.3, -0.32)], 0.015,
           mat="dark", segs=4)
    b.commit("legs", m)


# ------------------------------------------------------------------------------------------------
# rail wagon underframe
# ------------------------------------------------------------------------------------------------
@part("Underframe.Wagon", show=[{}, dict(style='spine'), dict(style='well', length=19.6)])
def underframe_wagon(b, length=14.0, style='flat', pivot_z=0.74, width=2.7):
    """Rail wagon underframe (length over headstocks; couplers and bogies are separate parts).
    style 'flat' : fish-belly centre sill and side sills, bolsters, headstocks, cross bearers, plate
                   deck with stake pockets, brake reservoir, corner steps.
    style 'spine': deep fish-belly centre spine only, with transverse container bolsters carrying
                   twist-lock stubs at the 20 ft positions (skeletal intermodal wagon).
    style 'well' : well (double-stack type) wagon: deep side sills and a low floor between the bogies
                   with vertical end bulkheads and corner locating stubs, raised end platforms over the
                   bogies.  Clear well length = length - 7.2 (19.6 -> 12.4 m = 40 ft; 14.0 -> 6.8 m =
                   20 ft).
    ORIGIN: centre of the wagon, z=0 at TOP OF RAIL.  Extent: x +-length/2, y +-width/2 (well: at
    least +-1.45, clear inside width 2.66), z 0.28 (well) / 0.36 (spine) / 0.50 (flat) .. STD
    RAIL_DECK_Z (1.10; twist-lock stubs +0.06).
    Params: length, style, pivot_z (height of the bogie centre-pivot above rail; the default 0.74
    matches the 'pivot' socket of A.Bogie.Rail), width.
    The underframe keeps clear of A.Bogie.Rail: nothing below z=0.97 over the bogies except the centre
    sill / bolster centre (|y| < 0.72) and the side sills (|y| > 1.2).
    Sockets: bogie_front / bogie_rear (x = +-(length/2-1.9), z = pivot_z), coupler_front / coupler_rear
    (headstock face at STD COUPLER_Z; coupler_rear is rotated 180 deg about Z so couplers point out),
    deck (centre of the load plane: deck top for flat, container seat plane for spine - both at STD
    RAIL_DECK_Z - or the well floor top, z=0.33, for well), deck_front / deck_rear (ends of the load
    plane at the same height)."""
    L, W = length, width
    hx = L / 2
    xb = hx - 1.9
    DZ = STD["RAIL_DECK_Z"]
    CZ = STD["COUPLER_Z"]
    T = DZ - 0.05
    belly = xb - 1.9 > 0.4
    m = b.buf()

    def fish(top, deep, y, w, web=None, end=pivot_z):
        end = min(end, top - 0.10)
        tp = [(hx, top), (-hx, top)]
        if belly:
            bt = [(hx, end), (xb - 0.95, end), (xb - 1.9, deep), (-xb + 1.9, deep), (-xb + 0.95, end), (-hx, end)]
        else:
            bt = [(hx, end), (-hx, end)]
        _girder(m, tp, bt, y, w, web=web)

    def headstocks(w, z0=0.70):
        for s in (1, -1):
            m.box((0.12, w, T - z0), at=(s * (hx - 0.06), 0, z0), origin='b', mat="body")
            m.box((0.50, 0.42, 0.30), at=(s * (hx - 0.25), 0, CZ), mat="metal")     # draft gear pocket
            for sy in (1, -1):       # corner steps + grab irons
                m.box((0.06, 0.34, 0.04), at=(s * (hx - 0.10), sy * (w / 2 - 0.22), 0.42), mat="dark")
                m.box((0.04, 0.04, z0 - 0.40), at=(s * (hx - 0.10), sy * (w / 2 - 0.07), 0.42), origin='b', mat="dark")
                m.box((0.04, 0.04, z0 - 0.40), at=(s * (hx - 0.10), sy * (w / 2 - 0.37), 0.42), origin='b', mat="dark")

    def bolsters(w, top):
        """Body bolster: full depth down to the pivot only between the wheels, shallow (clear of the
        bogie side frames) outboard."""
        pz = min(pivot_z, top - 0.10)
        clr = min(top - 0.05, max(pz, 0.97))
        prof = [(-w / 2, top), (w / 2, top), (w / 2, clr), (0.80, clr), (0.72, pz), (-0.72, pz), (-0.80, clr),
                (-w / 2, clr)]
        for s in (1, -1):
            m.extrude(prof, 0.55, plane='YZ', at=(s * xb, 0, 0), mat="body")
            m.cyl(0.22, 0.06, axis='Z', at=(s * xb, 0, pz + 0.03), mat="metal", segs=10)

    def brake_gear():
        m.cyl(0.19, 1.1, axis='X', at=(0.9, 0.52, 0.66), mat="metal", segs=10)
        m.box((0.5, 0.3, 0.3), at=(-0.6, -0.5, 0.66), mat="dark")

    if style == 'spine':
        seat = DZ
        st = seat - 0.10
        fish(st, 0.36, 0, 0.62)
        m.box((2 * hx - 0.3, 0.80, 0.04), at=(0, 0, st - 0.04), origin='b', mat="body")
        headstocks(2.3)
        bolsters(2.3, st)
        n20 = max(1, int((L - 0.8) // 6.096))
        span = n20 * 6.096
        cw = STD["CONT_W"]
        for i in range(n20 + 1):
            x = span / 2 - i * 6.096
            edge = i in (0, n20)
            offs = (0.0,) if edge else (-0.13, 0.13)
            xa = x - (0.10 if i == 0 else (-0.10 if i == n20 else 0.0))
            if abs(abs(xa) - xb) < 1.6:
                # over a bogie: shallow constant-depth bolster that clears wheels and side frames
                prof = [(-cw / 2, seat), (cw / 2, seat), (cw / 2, seat - 0.12), (-cw / 2, seat - 0.12)]
            else:
                prof = [(-cw / 2, seat), (cw / 2, seat), (cw / 2, seat - 0.14), (0.35, seat - 0.34),
                        (-0.35, seat - 0.34), (-cw / 2, seat - 0.14)]
            m.extrude(prof, 0.22 if edge else 0.42, plane='YZ', at=(xa, 0, 0), mat="body")
            for o in offs:
                for sy in (1, -1):
                    m.box((0.10, 0.10, 0.06), at=(xa + o, sy * (cw / 2 - 0.085), seat), origin='b', mat="metal")
        if belly:
            brake_gear()
        deck_z, d0, d1 = seat, span / 2, -span / 2
        # end walkways
        for s in (1, -1):
            if hx - span / 2 > 0.35:
                m.box((hx - span / 2 - 0.2, 2.3, 0.04), at=(s * (hx + span / 2 + 0.2) / 2, 0, st - 0.03),
                      origin='b', mat="dark")
    elif style == 'well':
        W = max(W, 2.9)                    # the well must clear a 2.44 m container
        wx = max(1.0, xb - 1.7)            # half length of the well
        fz = 0.28                          # underside of well floor
        ft = fz + 0.05
        lo = min(pivot_z, T - 0.10) - 0.10
        for s in (1, -1):
            y = s * (W / 2 - 0.06)
            _girder(m, [(hx, DZ), (-hx, DZ)],
                    [(hx, lo), (wx + 0.5, lo), (wx, fz), (-wx, fz), (-wx - 0.5, lo), (-hx, lo)], y, 0.12)
            # top chord cap
            m.box((2 * hx, 0.18, 0.05), at=(0, s * (W / 2 - 0.09), DZ - 0.05), origin='b', mat="body")
        m.box((2 * wx, W - 0.12, 0.05), at=(0, 0, fz), origin='b', mat="dark")
        for x in _seq(-wx, wx, 1.5):
            m.box((0.10, W - 0.2, 0.14), at=(x, 0, fz - 0.02), origin='b', mat="body")
        for s in (1, -1):
            # vertical well bulkhead (clear of the inboard wheels) + end platform over the bogie
            m.box((0.10, W - 0.24, DZ - fz), at=(s * (wx + 0.05), 0, fz), origin='b', mat="body")
            m.box((hx - wx - 0.10, W - 0.2, 0.06), at=(s * (hx + wx + 0.10) / 2, 0, T - 0.01), origin='b', mat="body")
            m.box((hx - wx - 0.2, 0.5, T - min(pivot_z, T - 0.1)), at=(s * (hx + wx) / 2, 0, min(pivot_z, T - 0.1)),
                  origin='b')
        # corner locating stubs for the largest ISO box that fits
        cw = STD["CONT_W"]
        fit = [l for l in (STD["CONT_L40"], STD["CONT_L20"]) if l <= 2 * wx - 0.1]
        if fit:
            for sx in (1, -1):
                for sy in (1, -1):
                    m.box((0.10, 0.10, 0.06), at=(sx * (fit[0] / 2 - 0.10), sy * (cw / 2 - 0.085), ft), origin='b',
                          mat="metal")
        headstocks(W)
        bolsters(W - 0.3, T)
        deck_z, d0, d1 = ft, wx, -wx
    else:
        fish(T, 0.50, 0, 0.46)
        for s in (1, -1):
            fish(T, 0.68, s * (W / 2 - 0.07), 0.14, web=0.03, end=0.84)
        headstocks(W)
        bolsters(W - 0.1, T)
        for x in _seq(-xb + 1.2, xb - 1.2, 1.45) if belly else []:
            m.box((0.08, W - 0.1, 0.16), at=(x, 0, T - 0.16), origin='b', mat="body")
        m.box((L, W, 0.05), at=(0, 0, T), origin='b', mat="dark")
        for x in _seq(-hx, hx, 1.25):
            for s in (1, -1):
                m.box((0.12, 0.05, 0.20), at=(x, s * (W / 2 + 0.025), DZ - 0.12), mat="metal")
        if belly:
            brake_gear()
        deck_z, d0, d1 = DZ, hx, -hx
    # handbrake wheel at the rear-left corner
    m.tube((-hx + 0.02, W / 2 - 0.5, 0.75), (-hx - 0.06, W / 2 - 0.5, 0.75), 0.18, mat="dark", segs=10)
    b.commit("underframe", m)
    b.socket("bogie_front", at=(xb, 0, pivot_z))
    b.socket("bogie_rear", at=(-xb, 0, pivot_z))
    b.socket("coupler_front", at=(hx, 0, CZ))
    b.socket("coupler_rear", at=(-hx, 0, CZ), rot=(0, 0, 180))
    b.socket("deck", at=(0, 0, deck_z))
    b.socket("deck_front", at=(d0, 0, deck_z))
    b.socket("deck_rear", at=(d1, 0, deck_z))


# ------------------------------------------------------------------------------------------------
# SPMT
# ------------------------------------------------------------------------------------------------
SPMT_DEPTH = 0.60        # spine box girder depth
SPMT_PAD_Z = -0.35       # underside of the slew pads = axle mount plane
SPMT_AXLE_Y = 0.72


@part("Platform.SPMT", show=[{}, dict(lines=6)])
def platform_spmt(b, lines=4):
    """Self-propelled modular transporter deck module: 0.70 m wide x 0.60 m deep spine box girder, a
    shallow cross beam per axle line with slew-ring pads, edge beams, flat deck plates with lashing
    strips, coupling lugs on both end faces.
    ORIGIN: centre of the DECK TOP (z=0; ground is at -STD SPMT_DECK_Z).  Extent: x +-lines*0.7 (lugs
    +0.07), y +-STD SPMT_W/2, z 0 .. -0.60 (spine; cross beams and pads only to -0.35).
    Params: lines (number of axle lines; length = lines * STD SPMT_AXLE_SPACING).
    Sockets: axle_<i>_l / axle_<i>_r for i = 1..lines counted from the front, at the underside of the
    slew pad (y = +-0.72, z = -0.35: a default P.Axle.SPMT, drop=1.15, attached by its origin puts the
    deck at STD SPMT_DECK_Z = 1.50); front / rear (centre of the end coupling face at deck-top level;
    'rear' is rotated 180 deg about Z so that a part authored to extend +X from its coupling face - e.g.
    P.PowerPack.SPMT or another platform's 'front' - attaches on either end)."""
    W = STD["SPMT_W"]
    sp = STD["SPMT_AXLE_SPACING"]
    L = lines * sp
    hx = L / 2
    D = SPMT_DEPTH
    PZ = SPMT_PAD_Z
    m = b.buf()
    m.box((L, W, 0.05), at=(0, 0, -0.05), origin='b', mat="body")
    m.box((L, 0.70, D - 0.05), at=(0, 0, -D), origin='b', mat="body")
    for s in (1, -1):
        m.box((L, 0.10, 0.19), at=(0, s * (W / 2 - 0.05), -0.24), origin='b', mat="body")
        # lashing strip on the deck edge
        m.box((L - 0.3, 0.10, 0.012), at=(0, s * (W / 2 - 0.22), 0), origin='b', mat="dark")
    ye = SPMT_AXLE_Y + 0.30
    prof = [(-W / 2 + 0.05, -0.05), (W / 2 - 0.05, -0.05), (W / 2 - 0.05, -0.24), (ye, PZ + 0.03),
            (-ye, PZ + 0.03), (-W / 2 + 0.05, -0.24)]
    for i in range(lines):
        x = hx - sp / 2 - i * sp
        m.extrude(prof, 0.40, plane='YZ', at=(x, 0, 0), mat="body")
        for s in (1, -1):
            m.cyl(0.27, 0.05, axis='Z', at=(x, s * SPMT_AXLE_Y, PZ + 0.025), mat="metal", segs=12)
        b.socket(f"axle_{i + 1}_l", at=(x, SPMT_AXLE_Y, PZ))
        b.socket(f"axle_{i + 1}_r", at=(x, -SPMT_AXLE_Y, PZ))
    for s in (1, -1):
        # end plate + coupling lugs
        m.box((0.05, W, 0.24), at=(s * (hx - 0.025), 0, -0.24), origin='b', mat="body")
        for y in (-0.52, 0.52):
            m.box((0.10, 0.12, 0.16), at=(s * (hx + 0.02), y, -0.13), mat="metal")
            m.box((0.10, 0.12, 0.16), at=(s * (hx + 0.02), y * 0.5, -0.50), mat="metal")
    b.commit("platform", m)
    b.socket("front", at=(hx, 0, 0))
    b.socket("rear", at=(-hx, 0, 0), rot=(0, 0, 180))


@part("PowerPack.SPMT", show=[{}, dict(cab=True)])
def powerpack_spmt(b, cab=False):
    """SPMT power pack unit (diesel engine + hydraulic pumps) that hangs cantilevered off the end of a
    P.Platform.SPMT, at or just above deck level so that a load can overhang it: coupling arms, skid
    frame, engine enclosure with louvred doors, radiator end, horizontal exhaust on the roof, fuel /
    hydraulic tank; optional tiny one-man drive cab (raked screen, visor roof) slung on the outer end.
    ORIGIN: centre of its COUPLING FACE at platform deck-top level (attach to the platform's 'front' or
    'rear' socket); the unit extends towards +X.
    Extent: x 0 .. 3.5 (4.45 with cab), y +-1.18 (cab step to +1.45), z -1.15 (0.35 m above ground) .. +0.10 (exhaust
    +0.30, cab roof +0.60).
    Params: cab.  Sockets: none."""
    z0 = -1.15
    m = b.buf()
    for s in (1, -1):
        # coupling arms: deep plates dropping from the deck-level pins to the skid frame
        m.extrude([(0.0, -0.02), (0.55, -0.02), (0.55, z0 + 0.08), (0.30, z0 + 0.08), (0.0, -0.58)], 0.12,
                  plane='XZ', at=(0, s * 0.52, 0), mat="metal")
        m.box((3.2, 0.14, 0.12), at=(1.9, s * 1.0, z0), origin='b', mat="dark")       # skid rails
    m.box((0.14, 2.14, 0.12), at=(0.37, 0, z0), origin='b', mat="dark")
    m.box((0.14, 2.14, 0.12), at=(3.43, 0, z0), origin='b', mat="dark")
    # engine enclosure
    m.box((2.15, 2.30, 1.07), at=(2.35, 0, z0 + 0.10), origin='b', mat="body")
    m.box((2.21, 2.36, 0.08), at=(2.35, 0, 0.02), origin='b', mat="body", taper=(0.96, 0.94))
    # hydraulic / fuel tank section next to the coupling
    m.box((0.70, 2.20, 0.95), at=(0.92, 0, z0 + 0.10), origin='b', mat="metal")
    m.cyl(0.07, 0.06, axis='Z', at=(0.85, 0.6, -0.07), mat="dark", segs=8)
    # louvred doors (both sides) and radiator grille on the outer end
    for s in (1, -1):
        for x in (1.75, 2.75):
            m.box((0.80, 0.03, 0.75), at=(x, s * 1.155, z0 + 0.25), origin='b', mat="dark")
    m.box((0.03, 1.80, 0.85), at=(3.435, 0, z0 + 0.20), origin='b', mat="dark")
    # exhaust: muffler lying along the roof edge, short tail pipe
    m.cyl(0.10, 0.90, axis='X', at=(2.1, -0.85, 0.20), mat="metal", segs=8)
    m.tube((2.55, -0.85, 0.20), (2.95, -0.85, 0.22), 0.05, mat="dark", segs=6)
    for x in (1.8, 2.4):
        m.box((0.06, 0.16, 0.06), at=(x, -0.85, 0.08), origin='b', mat="dark")
    b.commit("powerpack", m)
    if cab:
        c = b.buf()
        x0, x1, y0, y1 = 3.50, 4.45, 0.15, 1.15
        zf, zs, zt = -1.10, -0.30, 0.52
        rake = (zt - zs) * 0.176          # 10 degrees
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        c.box((x1 - x0, y1 - y0, zs - zf), at=(cx, cy, zf), origin='b', mat="body")
        c.extrude([(x0 + 0.02, zs), (x1 - 0.02, zs), (x1 - 0.02 - rake, zt), (x0 + 0.02, zt)], y1 - y0 - 0.04,
                  plane='XZ', at=(0, cy, 0), mat="glass")
        for py in (y0 + 0.035, y1 - 0.035):
            c.beam((x0 + 0.035, py, zs), (x0 + 0.035, py, zt), 0.07, 0.07, mat="body", up=(1, 0, 0))
            c.beam((x1 - 0.035, py, zs), (x1 - 0.035 - rake, py, zt), 0.07, 0.07, mat="body", up=(0, 1, 0))
        rx0, rx1 = x0 - 0.04, x1 - rake + 0.14
        c.box((rx1 - rx0, y1 - y0 + 0.16, 0.08), at=((rx0 + rx1) / 2, cy, zt), origin='b', mat="body")
        c.box((0.5, 0.3, 0.04), at=(cx, y1 + 0.15, zf), origin='b', mat="dark")       # step
        c.box((0.04, 0.04, 0.9), at=(x0 + 0.1, y1 + 0.02, zf + 0.3), origin='b', mat="accent")   # grab rail
        b.commit("cab", c)
        b.light("work", "work", at=(rx1 + 0.05, cy, zt), pitch=-32)


# ------------------------------------------------------------------------------------------------
# mining haul truck frame
# ------------------------------------------------------------------------------------------------
@part("Frame.Haul", show=[{}])
def frame_haul(b, length=11.0, wheelbase=5.9, deck_w=7.0, deck_z=4.3, hinge_z=2.78):
    """Rigid mining haul truck main frame (CAT 793 class, for STD HAUL_TIRE_D tyres): two deep box
    rails with cross tubes and a rear tail-casting carrying the dump-body hinge lugs; front bumper;
    radiator / engine housing; full-width operator deck over the front half of the front tyres (it
    ends at x=0: the body's sloped front wall and canopy cover the rest) with handrails, the diagonal
    access stairway across the radiator grille; mud flaps behind the front tyres; front strut cross beam with
    mounting caps, steering cross member, rear suspension cylinders and the A-frame pivot cross tube
    (the front struts and the A-frame itself belong to P.Axle.Haul.Front / .Rear); hoist brackets;
    fuel tank (left) and hydraulic tank (right) outboard between the wheels.  The rails are shallow
    where they bridge over the rear axle housing.
    ORIGIN: centreline, x=0 at the FRONT AXLE, z=0 at GROUND.
    Extent: x +3.6 (stairs / bumper front) .. 3.6-length, y +-deck_w/2, z 0.75 (ladder; structure from
    1.2) .. deck_z+1.1 (handrail).
    Params: length (bumper to frame tail), wheelbase, deck_w, deck_z (deck top above ground), hinge_z
    (height of the body pivot axis; 2.78 is what P.Body.Dump.Rock is designed for: its stringers
    then rest on the pads at 2.71; min 2.73).
    Sockets: axle_front, axle_rear (axle centres at tyre radius 1.8), hinge (dump body pivot axis,
    centreline), hoist_l / hoist_r (lower pins of the body hoist rams on brackets outboard of
    the rails at (1.9 ahead of the rear axle, +-1.25, 1.95) = the 'eye_l/r' points P.Body.Dump.Rock
    draws its own rams to), strut_front_l/_r and
    strut_rear_l/_r (front: where the front axle's strut tops meet the caps under the cross beam;
    rear: the lower pins of the frame's rear suspension cylinders = the rear axle's strut sockets),
    pivot (rear A-frame nose ball, on the pivot cross tube), cab (deck
    top, front-left: centre of the cab footprint), deck (deck top centre), body_rest (top of the rails
    mid-frame where the body sits when lowered)."""
    R = STD["HAUL_TIRE_D"] / 2
    x_front = 3.6
    tail = x_front - length
    wheelbase = max(3.5, min(wheelbase, length - x_front - 1.5))
    xr = -wheelbase
    hw = deck_w / 2
    yr = 0.78
    rail_top = 2.70
    m = b.buf()
    # ---- main rails (box section) -------------------------------------------------------------
    # the rails arch over the rear axle housing (its tubes reach R+0.60; the bowl, R+0.85, sits between
    # the rails) with a shallow section, then deepen again into the tail casting
    rear_top = rail_top - 0.07    # + 0.08 pads = underside of the body stringers (hinge - 0.07)
    ab = R + 0.65                 # rail underside over the axle
    xk = max(-2.0, xr + 3.3)      # end of the deep mid section
    top = [(2.7, rail_top), (xk + 0.4, rail_top), (xk - 0.2, rear_top), (tail, rear_top)]
    bot = [(2.7, 2.05), (0.6, 1.85), (xk, 1.70), (xr + 2.9, 1.72), (xr + 1.5, ab - 0.03), (xr + 1.05, ab),
           (xr - 0.95, ab), (xr - 1.05, ab - 0.25), (tail, ab - 0.25)]
    for s in (1, -1):
        _girder(m, top, bot, s * yr, 0.42)
    # cross members / torque tubes; steering cross member (anchor of the front axle's steering rams)
    m.box((0.5, 2 * yr, 0.55), at=(2.4, 0, 2.38))
    m.box((0.5, 2 * yr, 0.26), at=(-0.3, 0, 2.06))
    m.tube((xk - 0.3, -yr, 2.15), (xk - 0.3, yr, 2.15), 0.26, mat="body", segs=10)
    # A-frame nose pivot cross tube (the rear axle's 'pivot' socket)
    xp = xr + 2.59
    m.tube((xp, -yr, 1.90), (xp, yr, 1.90), 0.19, mat="body", segs=8)
    m.cyl(0.30, 0.44, axis='Y', at=(xp, 0, 1.90), mat="metal", segs=10)
    xh = xr + 1.9                 # body hoist lower pins: brackets outboard of the rails
    for s in (1, -1):
        m.extrude([(xh - 0.06, 2.55), (xh + 0.60, 2.55), (xh + 0.20, 1.78), (xh - 0.06, 1.78)], 0.14, plane='XZ',
                  at=(0, s * 1.25, 0), mat="metal")
        m.box((0.45, 0.30, 0.26), at=(xh + 0.15, s * 1.09, 2.42), mat="body")
        # rear suspension cylinders: from the rails down to the clevis pins on the back of the axle
        # housing (the rear axle's strut_l / strut_r sockets)
        m.ram((xr - 0.64, s * 0.72, ab + 0.04), (xr - 0.64, s * 0.72, R + 0.24), r=0.21, frac=0.6)
        m.cyl(0.25, 0.14, axis='Y', at=(xr - 0.64, s * 0.72, R + 0.24), mat="dark", segs=8)
    m.tube((tail + 0.35, -yr - 0.25, ab - 0.05), (tail + 0.35, yr + 0.25, ab - 0.05), 0.22, mat="body", segs=10)
    # ---- body hinge lugs at the tail ----------------------------------------------------------
    hx, hz = tail + 0.55, max(hinge_z, rear_top + 0.10)
    for s in (1, -1):
        m.extrude([(hx + 0.75, rear_top - 0.05), (hx + 0.22, hz + 0.20), (hx - 0.22, hz + 0.20),
                   (hx - 0.50, rear_top - 0.05)], 0.20, plane='XZ', at=(0, s * yr, 0), mat="metal")
    m.tube((hx, -yr - 0.22, hz), (hx, yr + 0.22, hz), 0.11, mat="dark", segs=8)
    # body rest pads on the rails
    for s in (1, -1):
        m.box((xk - 0.6 - xr, 0.36, 0.08), at=((xr + xk - 0.6) / 2, s * yr, rear_top), origin='b', mat="dark")
    # ---- front strut cross beam with mounting caps (the struts belong to P.Axle.Haul.Front, whose
    # strut tops land at y=+-1.78, z=R+2.02; works with its crossmember=True or False) ---------------
    sz = R + 2.02
    bz1 = max(sz + 0.25, deck_z - 0.12)
    m.box((0.7, 4.0, bz1 - sz), at=(0.05, 0, sz), origin='b')
    for s in (1, -1):
        m.cyl(0.46, 0.10, axis='Z', at=(0.0, s * 1.78, sz + 0.05), mat="metal", segs=12)
    # ---- bumper -------------------------------------------------------------------------------
    m.extrude([(2.55, -2.9), (3.0, -2.9), (3.0, 2.9), (2.55, 2.9), (2.2, 2.3), (2.2, -2.3)], 0.7, plane='XY',
              at=(0, 0, 1.25), center=False, mat="body")
    for s in (1, -1):
        m.box((0.6, 0.3, 0.5), at=(2.5, s * yr, 1.95), origin='b', mat="body")
        m.box((0.05, 0.5, 0.3), at=(3.02, s * 2.3, 1.6), mat="dark")          # light pods
    # ---- radiator + engine housing ------------------------------------------------------------
    m.box((0.75, 3.0, deck_z - 1.95), at=(2.60, 0, 1.95), origin='b', mat="body")
    m.box((0.04, 2.6, deck_z - 2.35), at=(2.99, 0, 2.15), origin='b', mat="dark")
    ht = deck_z - 0.1             # housing top; its back slopes forward to clear the body's front wall
    hk = min(ht, rail_top + 0.35)
    m.extrude([(2.3, rail_top), (2.3, ht), (-0.8 + 0.5 * (ht - hk) - 0.02, ht), (-0.8, hk), (-0.8, rail_top)], 2.2,
              plane='XZ', mat="body")
    m.box((1.2, 1.9, 0.9), at=(1.6, 0, 1.75), origin='b', mat="metal")          # engine sump/block under rails
    # ---- deck -----------------------------------------------------------------------------------
    dx0, dx1 = 2.98, 0.0          # the deck ends over the front axle: the body's front wall leans over the rest
    xfl = -R - 0.22               # mud flap line behind the front tyres
    m.box((dx0 - dx1, deck_w, 0.12), at=((dx0 + dx1) / 2, 0, deck_z - 0.12), origin='b', mat="body")
    # raised engine hood between the two side walkways, air cleaners on the right walkway
    m.box((dx0 - dx1 - 0.6, 2.1, 0.32), at=((dx0 + dx1) / 2 + 0.3, 0, deck_z), origin='b', mat="body", taper=(0.97, 0.88))
    for y in (-1.55, -2.15):
        m.cyl(0.24, 0.9, axis='X', at=(dx0 - 0.75, y, deck_z + 0.30), mat="metal", segs=10)
        m.box((0.5, 0.2, 0.08), at=(dx0 - 0.75, y, deck_z), origin='b', mat="dark")
    for s in (1, -1):
        # deck outriggers from the strut beam, fender plate behind the front tyre, mud flap
        m.beam((0.2, s * 1.95, sz + 0.12), (0.2, s * (hw - 0.3), deck_z - 0.12), 0.35, 0.22, mat="body",
               up=(1, 0, 0))
        m.beam((xfl, s * 0.95, rear_top - 0.12), (xfl, s * (hw - 0.15), rear_top + 0.25), 0.16, 0.16, mat="body",
               up=(1, 0, 0))
        m.box((0.06, hw - 1.95, 1.50), at=(xfl - 0.03, s * (hw + 1.65) / 2, rear_top + 0.20 - 1.50), origin='b',
              mat="dark")
    # ---- diagonal stairway across the grille (low on the right, up to the left deck) --------------
    sx0, sx1 = 3.02, 3.60
    ya, za = -2.0, 1.95
    yb_, zb = 1.7, deck_z
    for x in (sx0 + 0.03, sx1 - 0.03):
        m.beam((x, ya, za - 0.1), (x, yb_, zb - 0.1), 0.06, 0.22, mat="accent", up=(1, 0, 0))
    nst = max(3, int(round((zb - za) / 0.28)))
    for i in range(nst):
        t = (i + 0.5) / nst
        m.box((sx1 - sx0 - 0.08, 0.30, 0.04), at=((sx0 + sx1) / 2, ya + (yb_ - ya) * t, za + (zb - za) * t),
              mat="dark")
    m.handrail([(sx1 - 0.03, ya, za), (sx1 - 0.03, yb_, zb)], h=1.0, post_every=1.6)
    # top landing and bottom landing + ladder to ground
    m.box((sx1 - sx0 + 0.04, hw - yb_, 0.10), at=((sx0 + sx1) / 2 - 0.02, (hw + yb_) / 2, deck_z - 0.10), origin='b')
    m.box((sx1 - sx0, 0.8, 0.06), at=((sx0 + sx1) / 2, ya - 0.4, za - 0.03), origin='b', mat="dark")
    for y in (ya - 0.72, ya - 0.28):
        m.beam((sx1 - 0.1, y, za), (sx1 - 0.1, y, 0.75), 0.05, 0.05, mat="accent", up=(1, 0, 0))
    for z in (0.85, 1.15, 1.45, 1.75):
        m.box((0.05, 0.44, 0.04), at=(sx1 - 0.1, ya - 0.5, z), mat="accent")
    # ---- handrails ------------------------------------------------------------------------------
    e = 0.06
    m.handrail([(sx1 - 0.03, yb_, deck_z), (sx1 - 0.03, hw - e, deck_z), (dx1 + e, hw - e, deck_z)], post_every=1.8)
    m.handrail([(dx0 - e, yb_ - 0.9, deck_z), (dx0 - e, -hw + e, deck_z), (dx1 + e, -hw + e, deck_z)], post_every=1.8)
    # ---- tanks between the wheels ---------------------------------------------------------------
    tx0, tx1 = xfl - 0.28, xr + R + 0.35
    if tx0 - tx1 > 0.8:
        tl, tc = tx0 - tx1, (tx0 + tx1) / 2
        m.lathe([(0, -tl / 2), (0.55, -tl / 2), (0.68, -tl / 2 + 0.12), (0.68, tl / 2 - 0.12), (0.55, tl / 2),
                 (0, tl / 2)], axis='X', at=(tc, 2.45, 1.95), mat="metal", segs=12)
        m.box((tl, 1.15, 1.35), at=(tc, -2.35, 1.30), origin='b', mat="metal")
        m.box((tl * 0.7, 0.5, 0.06), at=(tc, -2.60, 2.65), origin='b', mat="dark")
        for sx in (-1, 1):
            m.cyl(0.70, 0.08, axis='X', at=(tc + sx * tl * 0.3, 2.45, 1.95), mat="dark", segs=12)
        for x in (tx0 - 0.2, tx0 - 0.7):      # cradle beams under the rails (the hoist rams pass above)
            m.box((0.14, 5.9, 0.20), at=(x, 0, 1.52), mat="body")
    b.commit("frame", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(3.1, s * 2.3, 1.6), pitch=-6, cd=40000, range=38)
    b.socket("axle_front", at=(0, 0, R))
    b.socket("axle_rear", at=(xr, 0, R))
    b.socket("hinge", at=(hx, 0, hz))
    b.socket("hoist_l", at=(xh, 1.25, 1.95))
    b.socket("hoist_r", at=(xh, -1.25, 1.95))
    b.socket("strut_front_l", at=(0, 1.78, sz))
    b.socket("strut_front_r", at=(0, -1.78, sz))
    b.socket("strut_rear_l", at=(xr - 0.64, 0.72, R + 0.24))
    b.socket("strut_rear_r", at=(xr - 0.64, -0.72, R + 0.24))
    b.socket("pivot", at=(xp, 0, 1.90))
    b.socket("cab", at=(1.55, hw - 1.25, deck_z))
    b.socket("deck", at=((dx0 + dx1) / 2, 0, deck_z))
    b.socket("body_rest", at=((xr + xk - 0.6) / 2, 0, rear_top + 0.08))
