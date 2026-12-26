"""Machines every truck lover expects: fire engines, buses, cars, refuse truck, concrete pump, log and car carriers,
recovery truck, sweeper (V.Fire.*, V.Bus, V.Car, V.Truck.*), small building-site machines (V.Excavator.Mini,
V.Loader.Backhoe, V.Telehandler, V.Roller.*, V.Paver, V.Drill.Piling, V.Tractor.Farm), V.Crane.Tower and small craft
(V.Boat.*).

ORIGIN: on the ground, on the centreline, middle of the length (slewing machines: on the slew axis; boats: underside
of the hull at midships, with a `waterline` socket).  Everything that moves is rigged with the joint names of
game/DESIGN.md.  Trucks are laid out in truck coordinates (x=0 at the front axle) under a root empty that _Veh.finish()
slides into place.
"""
from math import sin, cos, radians, degrees, atan2, hypot, pi
from mathutils import Vector
from mvk.core import vehicle, STD, sock, sockets, coll_bounds, local_matrix, xform
from mvk.assemblies.road import truck_cab_chassis, truck_cab
from mvk.assemblies.running_gear import undercarriage_crawler
from mvk.assemblies.arms import arm_backhoe, _cylinder
from mvk.parts.chassis import chassis_truck, underrun_rear, landing_gear
from mvk.parts.wheels import axle_truck, axle_light, axle_em, wheel_em, wheel_road, mudguard_truck
from mvk.parts.road import axle_trailer
from mvk.parts.cabs import cab_operator, _Shell, _arc, _pane
from mvk.parts.crawler import track_crawler
from mvk.parts.special import outrigger
from mvk.parts.bodies import load_heap
from mvk.parts.extra import (cab_crew, car_body, car_axles, bus_body, body_refuse, ladder_aerial, drum_roller, hull_craft,
                             lower_body, arch_trim, side_rect, end_rect, shutter, beacon_bar, tail_lamps,
                             CAR_R, CAR_W, CAR_TRACK)
from mvk.vehicles.marine import _flag, _radar, _smoke

FT, TS = STD["FRAME_TOP"], STD["TANDEM_SPACING"]
AZ = STD["ROAD_AXLE_Z"]
HW = STD["ROAD_W"] / 2


def _rot(p, a):
    c, s = cos(radians(a)), sin(radians(a))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


class _Veh:
    """A machine under one root empty; finish() centres it."""

    def __init__(self, b):
        self.b, self.root, self.marks = b, b.empty("root"), []

    def add(self, coll, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0, name=None, parent=None):
        return self.b.add(coll, at=at, rot=rot, scale=scale, name=name, parent=parent or self.root)

    def commit(self, name, buf, at=(0, 0, 0), rot=(0, 0, 0), parent=None):
        return self.b.commit(name, buf, at=at, rot=rot, parent=parent or self.root)

    def add_buf(self, name, buf, at, scale, parent=None):
        m = self.b.buf()
        m.merge(buf, at=at, scale=scale)
        return self.commit(name, m, parent=parent)

    def joint(self, name, kind, at=(0, 0, 0), rot=(0, 0, 0), parent=None, **rec):
        return self.b.joint(name, kind, at=at, rot=rot, parent=parent or self.root, **rec)

    def point(self, name, at, parent=None, rot=(0, 0, 0), **rec):
        return self.b.rig(self.b.empty("pt." + name, at=at, rot=rot, parent=parent or self.root), name=name, **rec)

    def light(self, name, kind, at, parent=None, **kw):
        return self.b.light(name, kind, at=at, parent=parent or self.root, **kw)

    def ram(self, name, pivot, base, lug, now, rng, r, on0, on1, ys=(0.0,)):
        """Cylinder from the fixed pin `base` to the pin `lug` of a member that pitches about `pivot`.  base and pivot
        are (x, z) in the frame `on0` hangs in (root space, slew 0), lug (x, z) in the member's own frame."""
        def p(a):
            q = _rot(lug, a)
            return (pivot[0] + q[0], pivot[1] + q[1])
        L = [hypot(p(a)[0] - base[0], p(a)[1] - base[1]) for a in [rng[0] + (rng[1] - rng[0]) * i / 12 for i in range(13)]]
        _cylinder(self.b, name, base, p(now), r, L, on0 or self.root, on1, ys=ys)

    def mark(self, name, at):
        self.marks.append((name, Vector(at)))

    def finish(self, x0=None, x1=None):
        mn, mx = coll_bounds(self.b.coll, force=True)
        x0, x1 = mn.x if x0 is None else x0, mx.x if x1 is None else x1
        off = Vector((-(x0 + x1) / 2, 0, 0))
        self.root.matrix_basis.translation = off
        for n, p in self.marks + [("front", Vector((x1, 0, 0))), ("rear", Vector((x0, 0, 0)))]:
            self.b.socket(n, at=tuple(p + off))


def _roof(v, at, scale, style='loader', parent=None):
    """White roof over a P.Cab.Operator placed with the same at / scale: the machine's second colour from above."""
    z, x, L, W = (2.18, 0.03, 1.90, 1.46) if style == 'loader' else (1.88, -0.05, 1.94, 1.38)
    m = v.b.buf()
    m.box((L + 0.04, W + 0.04, 0.095), at=(x, 0, z - 0.01), origin='b', mat="white")
    m.box((L - 0.32, W - 0.20, 0.06), at=(x - 0.06, 0, z + 0.08), origin='b', mat="white", taper=(0.9, 0.85))
    v.add_buf("cab_roof", m, at, scale, parent)


def _chassis(v, wb, tail, axles=1, cab_back=-1.9, steer=0.0):
    """Bare rolling chassis for a vehicle that brings its own cab and full-width body."""
    ch = chassis_truck(length=round(1.4 + wb + tail, 3), front_overhang=1.4, wheelbase=wb, rear_axles=axles, cab_back=cab_back)
    v.add(ch, at=(0, 0, FT), name="frame")
    v.add(axle_truck(dual=False, drive=False, steer=True, steer_angle=steer), at=(0, 0, AZ), name="axle_front")
    for i in range(axles):
        v.add(axle_truck(), at=(-wb + (TS * (0.5 - i) if axles == 2 else 0), 0, AZ), name=f"axle_rear_{i + 1}")


def _cabchassis(v, **kw):
    cc = truck_cab_chassis(**kw)
    v.add(cc, name="cab_chassis")
    return cc, coll_bounds(cc)


# ==============================================================================================
# fire engines
# ==============================================================================================
def _fire_body(m, x0, x1, z1, wb, axles, hw=1.24, z0=0.50):
    """Locker body from x0 (front) to x1 with rear wheel arches and the livery stripe."""
    ar = [(-wb + (TS * (0.5 - i) if axles == 2 else 0), AZ, AZ + 0.10) for i in range(axles)]
    lower_body(m, [(x0, z0), (x0, z1), (x1, z1), (x1, z0)], z0, hw, ar)
    for x, z, r in ar:
        arch_trim(m, x, z, r, hw - 0.005, w=0.06, t=0.05, mat="metal")
    side_rect(m, x1, x0, FT + 0.24, FT + 0.42, hw, mat="white", t=0.045)
    side_rect(m, x1, x0, FT + 0.17, FT + 0.24, hw, mat="accent", t=0.045)
    return min(a[0] for a in ar) - AZ - 0.2, max(a[0] for a in ar) + AZ + 0.2


def _pump_panel(m, x, y=0.0):
    m.box((0.05, 1.15, 1.25), at=(x, y, 1.45), mat="metal")
    for i in range(4):
        m.cyl(0.10, 0.05, axis='X', at=(x - 0.03, y - 0.39 + 0.26 * i, 1.85), mat="white", segs=10)
    for i in range(2):
        for j in range(3):
            m.cyl(0.08, 0.16, axis='X', at=(x - 0.08, y - 0.36 + 0.36 * j, 1.05 + 0.32 * i), mat="red" if i else "accent", segs=8)


@vehicle("Fire.Pumper", show=[{}])
def fire_pumper(b, steer=0.0):
    """Fire engine (pumper / water tender): crew cab, roller-shutter lockers all round, pump panel at the rear, roof
    with ladder, suction hoses and a water monitor.  8.1 x 2.5 x 3.4 m.
    Rig: cannon (yaw of the monitor, +-150), spray (its nozzle)."""
    v = _Veh(b)
    wb, tail, z1 = 4.35, 2.05, 2.70
    _chassis(v, wb, tail - 0.1, steer=steer)
    v.add(cab_crew(), at=(0, 0, FT), name="cab")
    m = b.buf()
    x0, x1, hw = -2.0, -wb - tail, 1.24
    a, c = _fire_body(m, x0, x1, z1, wb, 1)
    shutter(m, c + 0.06, x0 - 0.08, 0.62, z1 - 0.22, hw)
    shutter(m, a + 0.06, c - 0.06, 1.30, z1 - 0.22, hw)
    shutter(m, x1 + 0.08, a - 0.06, 0.62, z1 - 0.22, hw)
    # rear: pump panel, lamps, ladder to the roof, step
    _pump_panel(m, x1 - 0.01)
    tail_lamps(m, x1, 0.98, 1.18, 0.75, 1.15)
    end_rect(m, x1, 0.72, 0.9, 0.62, 2.3, mat="accent", t=-0.015)
    m.box((0.36, 2.3, 0.06), at=(x1 - 0.16, 0, 0.52), mat="metal")
    for y in (-1.12, -0.78):
        m.tube((x1 - 0.10, y, 0.9), (x1 - 0.10, y, z1 + 0.55), 0.025, mat="white", segs=4)
    for i in range(6):
        m.tube((x1 - 0.10, -1.12, 1.0 + 0.33 * i), (x1 - 0.10, -0.78, 1.0 + 0.33 * i), 0.02, mat="white", segs=4)
    # roof: parapet, deck, hoses, lockers
    for s in (1, -1):
        m.box((x0 - x1, 0.07, 0.24), at=((x0 + x1) / 2, s * (hw - 0.05), z1), origin='b')
        m.box((x0 - x1, 0.09, 0.05), at=((x0 + x1) / 2, s * (hw - 0.05), z1 + 0.24), origin='b', mat="white")
    m.box((0.07, 2.4, 0.24), at=(x0 - 0.04, 0, z1), origin='b')
    m.box((x0 - x1 - 0.12, 2.3, 0.03), at=((x0 + x1) / 2, 0, z1), origin='b', mat="metal")
    m.box((2.6, 0.62, 0.36), at=(x1 + 1.5, 0.72, z1), origin='b', mat="white")
    for y in (-0.05, 0.17):
        m.tube((x1 + 0.2, y, z1 + 0.14), (x1 + 3.1, y, z1 + 0.14), 0.085, mat="dark", segs=8)
        m.tube((x1 + 0.12, y, z1 + 0.14), (x1 + 0.24, y, z1 + 0.14), 0.105, mat="accent", segs=8)
    for x in (x1 + 0.7, x1 + 3.2):
        m.box((0.08, 0.7, 0.36), at=(x, -0.70, z1), origin='b', mat="metal")
    beacon_bar(m, x1 + 0.12, z1 + 0.27, w=2.2)
    v.commit("body", m)
    v.add(ladder_aerial(length=4.2, w=0.55, h=0.16, pitch=0.35), at=(x1 + 0.05, -0.70, z1 + 0.36), name="ladder")
    xc = x0 - 0.75
    m = b.buf()
    m.cyl(0.16, 0.24, axis='Z', at=(xc, 0, z1 + 0.13), mat="metal", segs=10)
    v.commit("cannon_base", m)
    j = v.joint("cannon", "yaw", at=(xc, 0, z1 + 0.30), min=-150, max=150, rate=30)
    m = b.buf()
    m.box((0.26, 0.24, 0.20), mat="red")
    m.tube((0, 0, 0.08), (0.85, 0, 0.30), 0.075, mat="red", segs=8, r2=0.05)
    m.tube((0.85, 0, 0.30), (0.98, 0, 0.333), 0.075, mat="metal", segs=8)
    m.box((0.05, 0.5, 0.05), at=(-0.18, 0, 0.12), mat="dark")
    v.commit("cannon", m, parent=j)
    v.point("spray", (1.0, 0, 0.34), rot=(0, -14, 0), parent=j)
    v.light("scene_l", "wall", (-4.0, 1.35, 2.6), yaw=90, pitch=-35)
    v.light("scene_r", "wall", (-4.0, -1.35, 2.6), yaw=-90, pitch=-35)
    v.finish()


@vehicle("Fire.Ladder", show=[{}, dict(elevation=60.0, extension=5.0, slew=40.0)])
def fire_ladder(b, elevation=0.0, extension=0.0, slew=0.0, steer=0.0):
    """Aerial-ladder fire engine: 6x4 chassis, crew cab, low locker body, turntable over the rear axles carrying a
    four-section ladder that travels forward over the cab.  10.4 x 2.5 x 3.6 m, reach about 29 m.
    Rig: slew (yaw), boom (pitch 0 travel .. 75), extend / extend2 / extend3 (forward, 0..7 m each, equal values look
    right), tip, spray.  With the ladder raised the four stabilisers are out: that one does not drive."""
    v = _Veh(b)
    wb, tail, z1 = 5.0, 2.25, 1.92
    _chassis(v, wb, tail - 0.1, axles=2, steer=steer)
    v.add(cab_crew(), at=(0, 0, FT), name="cab")
    m = b.buf()
    x0, x1, hw = -2.0, -wb - tail, 1.24
    a, c = _fire_body(m, x0, x1, z1, wb, 2)
    n = 2
    for i in range(n):
        d = (x0 - 0.62 - c) / n
        shutter(m, c + d * i + 0.05, c + d * (i + 1) - 0.05, 0.62, z1 - 0.12, hw)
    shutter(m, a + 0.06, c - 0.06, 1.48, z1 - 0.10, hw)
    # stabiliser columns ahead of and behind the axles, pads tucked up
    for x in (x0 - 0.33, x1 + 0.22):
        for s in (1, -1):
            m.box((0.34, 0.10, 1.35), at=(x, s * (hw - 0.0), 0.52), origin='b', mat="accent")
            m.box((0.20, 0.30, 0.22), at=(x, s * (hw - 0.12), 0.32), origin='b', mat="metal")
            m.box((0.44, 0.44, 0.06), at=(x, s * (hw - 0.20), 0.27), origin='b', mat="dark")
            if elevation > 0:                            # at work: beams out, jacks on their pads
                m.box((0.20, 1.10, 0.20), at=(x, s * (hw + 0.35), 0.62), mat="metal")
                m.box((0.26, 0.26, 0.62), at=(x, s * (hw + 0.90), 0.38), origin='b', mat="accent")
                m.cyl(0.07, 0.40, axis='Z', at=(x, s * (hw + 0.90), 0.22), mat="metal", segs=8)
                m.box((0.56, 0.56, 0.06), at=(x, s * (hw + 0.90), 0.0), origin='b', mat="dark")
    m.box((x0 - x1 - 0.05, 2 * hw - 0.05, 0.04), at=((x0 + x1) / 2, 0, z1), origin='b', mat="metal")
    tail_lamps(m, x1, 0.98, 1.18, 0.95, 1.35)
    for i in range(6):                                  # rear chevrons
        end_rect(m, x1, 0.0 + 0.155 * i, 0.155 * (i + 1), 0.62, 1.75, mat="accent" if i % 2 else "red", t=-0.012)
    m.box((0.36, 2.3, 0.06), at=(x1 - 0.12, 0, 0.55), mat="metal")
    # hose lockers and handrail at the front of the deck, ladder cradle behind the cab
    for s in (1, -1):
        m.box((1.9, 0.62, 0.5), at=(x0 - 1.1, s * 0.86, z1 + 0.04), origin='b')
        m.box((1.8, 0.54, 0.03), at=(x0 - 1.1, s * 0.86, z1 + 0.54), origin='b', mat="metal")
        m.beam((x0 - 0.35, s * 0.55, z1), (x0 - 0.35, s * 0.55, 3.02), 0.11, mat="white", up=(1, 0, 0))
        m.beam((x0 - 1.1, s * 0.50, z1), (x0 - 0.35, s * 0.55, 2.7), 0.07, mat="white", up=(0, 1, 0))
    m.box((0.18, 1.35, 0.10), at=(x0 - 0.35, 0, 3.02), mat="white")
    xt, zt, zp = -wb - 0.75, z1 + 0.04, 3.10
    m.cyl(0.86, 0.16, axis='Z', at=(xt, 0, zt + 0.08), mat="dark", segs=20)
    v.commit("body", m)
    tz = zt + 0.16
    sl = v.joint("slew", "yaw", at=(xt, 0, tz), min=-180, max=180, rate=12)
    m = b.buf()
    m.cyl(1.06, 0.10, axis='Z', at=(0, 0, 0.05), mat="metal", segs=20)
    xp = -0.75                                          # ladder pivot in the turntable
    for s in (1, -1):
        m.extrude([(-1.05, 0.10), (0.85, 0.10), (0.55, 0.42), (xp + 0.22, zp - tz + 0.12), (xp - 0.16, zp - tz + 0.12)], 0.10,
                  plane='XZ', at=(0, s * 0.68, 0))
        m.cyl(0.13, 0.14, axis='Y', at=(xp, s * 0.68, zp - tz), mat="metal", segs=10)
    m.box((0.95, 1.26, 0.45), at=(-0.45, 0, 0.10), origin='b', mat="dark")
    m.box((0.5, 0.42, 0.62), at=(0.05, 0.96, 0.10), origin='b', mat="white")                     # operator's seat
    m.box((0.10, 0.42, 0.60), at=(-0.20, 0.96, 0.70), origin='b', mat="dark")
    m.box((0.14, 0.40, 0.95), at=(0.55, 0.96, 0.10), origin='b', mat="dark")
    m.handrail([(-0.45, 1.22, 0.1), (0.7, 1.22, 0.1)], h=0.95, post_every=0.6, mat="white")
    v.commit("turntable", m, parent=sl)
    el = v.joint("boom", "pitch", at=(xp, 0, zp - tz), rot=(0, -elevation, 0), parent=sl, min=0, max=75, rate=12)
    v.ram("ram_boom", (xt + xp, zp), (xt + 0.45, tz + 0.28), (3.1, -0.02), elevation, (0, 75), 0.10, sl, el, ys=(-0.42, 0.42))
    # four nested sections
    par, L = el, 8.5
    m = b.buf()
    for s in (1, -1):
        m.box((1.1, 0.10, 0.34), at=(0.35, s * 0.60, 0.06), mat="metal")
        m.box((0.5, 0.12, 0.16), at=(3.1, s * 0.50, 0.02), mat="metal")
    m.cyl(0.10, 1.3, axis='Y', at=(0, 0, 0), mat="metal", segs=8)
    m.cyl(0.05, 1.05, axis='Y', at=(3.1, 0, -0.02), mat="metal", segs=8)
    v.commit("ladder_foot", m, parent=el)
    dims_ = [(1.14, 0.56), (0.98, 0.48), (0.82, 0.40), (0.66, 0.32)]
    for i, (w, h) in enumerate(dims_):
        if i:
            par = v.joint("extend" + ("" if i == 1 else str(i)), "forward", at=(extension, 0, 0.045),
                          parent=par, min=0, max=7.0, rate=1.2)
        v.add(ladder_aerial(length=round(L - 0.12 * i, 2), w=w, h=h, mat="white"), at=(0.12, 0, 0.0), name=f"ladder_{i + 1}", parent=par)
    m = b.buf()                                          # monitor and lamps at the top
    xe = L + 0.05 - 0.36
    m.box((0.30, 0.74, 0.08), at=(xe, 0, 0.0), mat="red")
    m.tube((xe, 0, 0.05), (xe + 0.62, 0, 0.17), 0.055, mat="red", segs=8)
    for s in (1, -1):
        m.box((0.10, 0.20, 0.16), at=(xe + 0.2, s * 0.42, 0.10), mat="lens")
    v.commit("nozzle", m, parent=par)
    v.point("tip", (xe + 0.3, 0, -0.1), parent=par)
    v.point("spray", (xe + 0.65, 0, 0.18), rot=(0, -10, 0), parent=par)
    v.light("top", "work", (xe + 0.4, 0, 0.1), parent=par, pitch=-25)
    sl.matrix_basis = xform((xt, 0, tz), (0, 0, slew))
    v.finish(x0=x1 - 0.3, x1=1.52)


# ==============================================================================================
# buses and cars
# ==============================================================================================
@vehicle("Bus", show=[{}, dict(style='coach')])
def bus(b, style='city', steer=0.0):
    """'city': 12 m low-floor city bus; 'coach': 13 m three-axle touring coach.  Doors on the right."""
    body = bus_body(style=style)
    b.add(body, name="body")
    b.add(axle_truck(dual=False, drive=False, steer=True, steer_angle=steer), at=sock(body, "axle_front"), name="axle_front")
    b.add(axle_truck(), at=sock(body, "axle_rear"), name="axle_rear")
    if style == 'coach':
        b.add(axle_truck(dual=False, drive=False), at=sock(body, "axle_tag"), name="axle_tag")


@vehicle("Car", show=[{}, dict(style='estate')])
def car(b, style='hatch', steer=0.0):
    """Passenger car: 'hatch' (4.1 m) or 'estate' (4.7 m)."""
    b.add(car_body(style=style), name="body")
    xa, xr = car_axles(style)
    kw = dict(d=2 * CAR_R, w=CAR_W, track=CAR_TRACK)
    b.add(axle_light(drive=False, steer=True, steer_angle=steer, **kw), at=(xa, 0, CAR_R), name="axle_front")
    b.add(axle_light(drive=False, **kw), at=(xr, 0, CAR_R), name="axle_rear")


# ==============================================================================================
# working lorries
# ==============================================================================================
@vehicle("Truck.Refuse", show=[{}, dict(gate=-55.0)])
def truck_refuse(b, gate=0.0, steer=0.0):
    """Rear-loading refuse collection truck: low cab, 6x4, compactor body, tailgate hopper with a bin lift.
    Rig: arm (pitch of the whole tailgate about the top of the body, 0 shut .. -80 raised to empty), tilt (pitch of the bin
    lift, 0 bin on the ground side .. -135 emptied into the hopper)."""
    v = _Veh(b)
    L, xb = 5.2, -0.62
    cc, (mn, mx) = _cabchassis(v, config="6x4", cab="low", exhaust=False, wheelbase=4.0, rear_overhang=xb + L - 4.0 + 1.25, steer=steer)
    body = body_refuse(length=L)
    v.add(body, at=(xb, 0, FT + 0.06), name="body")
    h = sock(body, "hinge")
    hx, hz = xb + h.x, FT + 0.06 + h.z
    g = v.joint("arm", "pitch", at=(hx, 0, hz), rot=(0, -gate, 0), min=-80, max=0, rate=12)
    m = b.buf()
    hw = 1.21
    # cheeks of the hopper, back plate over the opening, floor trough
    cheek = [(0, 0.06), (-0.75, 0.0), (-1.42, -0.72), (-1.62, -1.25), (-1.62, -1.72), (-1.15, -2.28), (-0.35, -2.38), (0, -2.05)]
    for s in (1, -1):
        m.extrude(cheek, 0.10, plane='XZ', at=(0, s * (hw - 0.05), 0))
        m.beam((-0.2, s * (hw + 0.03), -1.15), (-1.45, s * (hw + 0.03), -1.15), 0.05, 0.10, mat="trim")
        m.beam((-0.15, s * (hw + 0.03), -0.25), (-0.15, s * (hw + 0.03), -2.0), 0.05, 0.10, mat="metal", up=(1, 0, 0))
    m.extrude([(0, 0.05), (-0.75, -0.01), (-1.41, -0.72), (-1.34, -0.80), (-0.70, -0.12), (0, -0.05)], 2 * hw - 0.2, plane='XZ')
    m.extrude([(-1.60, -1.72), (-1.13, -2.26), (-0.35, -2.36), (0, -2.03), (0, -1.90), (-0.35, -2.2), (-1.08, -2.12), (-1.50, -1.66)],
              2 * hw - 0.2, plane='XZ')
    m.box((0.05, 2 * hw - 0.2, 2.0), at=(-0.35, 0, -1.05), mat="dark")                            # packer plate
    m.box((0.95, 2 * hw - 0.2, 0.06), at=(-0.72, 0, -1.35), rot=(0, 25, 0), mat="dark")
    m.box((0.10, 2 * hw - 0.1, 0.14), at=(-1.58, 0, -1.66), mat="accent")                        # sill
    tail_lamps(m, -1.62, 1.02, 1.18, -1.72, -1.34)
    beacon_bar(m, -0.55, 0.02, w=1.3)
    for s in (1, -1):                                                                             # crew steps, grab rails
        m.box((0.42, 0.40, 0.05), at=(-1.45, s * 0.98, -2.62), mat="metal")
        for y in (0.82, 1.14):
            m.beam((-1.16, s * y, -2.18), (-1.38, s * y, -2.62), 0.06, 0.05, mat="metal", up=(0, 1, 0))
        m.tube((-1.52, s * (hw + 0.07), -0.95), (-1.68, s * (hw + 0.07), -1.6), 0.025, mat="accent", segs=4)
    v.commit("tailgate", m, parent=g)
    v.ram("ram_arm", (hx, hz), (hx + 1.55, hz - 0.62), (-0.42, -0.42), gate, (-80, 0), 0.07, None, g, ys=(-(hw + 0.09), hw + 0.09))
    m = b.buf()
    for s in (1, -1):
        m.box((0.24, 0.10, 0.24), at=(hx + 1.55, s * (hw + 0.05), hz - 0.62), mat="dark")
    v.commit("lugs", m)
    t = v.joint("tilt", "pitch", at=(-1.68, 0, -1.55), parent=g, min=-135, max=0, rate=60)
    m = b.buf()
    m.cyl(0.05, 1.5, axis='Y', mat="metal", segs=6)
    m.box((0.07, 1.4, 0.5), at=(-0.07, 0, -0.18), mat="dark")
    for y, mat in ((-0.38, "leaf"), (0.38, "trim")):                                             # two wheelie bins
        m.box((0.50, 0.50, 0.86), at=(-0.40, y, -1.02), origin='b', mat=mat, taper=(1.18, 1.16))
        m.box((0.64, 0.62, 0.06), at=(-0.42, y, -0.16), origin='b', mat=mat, rot=(0, -4, 0))
        for s in (1, -1):
            m.cyl(0.10, 0.06, axis='Y', at=(-0.20, y + s * 0.24, -0.98), mat="dark", segs=8)
    v.commit("bins", m, parent=t)
    v.finish(x0=hx - 1.7, x1=mx.x)


# ----------------------------------------------------------------------------------------------
PUMP = dict(L=(7.4, 7.0, 6.6, 6.2), y=(0.27, -0.27, -0.27, 0.27))


@vehicle("Truck.ConcretePump", show=[{}, dict(pose='stowed')])
def truck_concrete_pump(b, pose='work', slew=None, boom=None, stick=None, arm=None, arm2=None, steer=0.0):
    """Truck-mounted concrete pump: 8x4 low cab, four-section folding placing boom (27 m), hopper at the tail, outriggers.
    pose 'work' (boom arched to the front right, outriggers down: does not drive) or 'stowed' (boom folded over the
    truck: drives).  Angles override the pose.
    Rig: slew (yaw; 180 = over the tail = travel), boom (pitch above the horizon), stick, arm, arm2 (pitch of each
    section relative to the one before: 0 straight, -179.5 folded back), tip (end of the hose).
    In the work pose the limits are the ranges in which the hose stays above the ground, at any slew."""
    v = _Veh(b)
    work = pose == 'work'
    rest = dict(slew=-35.0, boom=76.0, stick=-66.0, arm=-36.0, arm2=-38.0) if work else \
        dict(slew=180.0, boom=0.0, stick=-179.5, arm=-179.5, arm2=-179.5)
    A = {k: (rest[k] if u is None else float(u)) for k, u in dict(slew=slew, boom=boom, stick=stick, arm=arm, arm2=arm2).items()}
    wb, ro = 5.9, 2.0
    cc, (mn, mx) = _cabchassis(v, config="8x4", cab="low", exhaust=False, wheelbase=wb, rear_overhang=ro, steer=steer)
    xp, zt, tail = -1.35, 2.95, -wb - ro
    m = b.buf()
    # subframe, pedestal, deck boxes, water tank
    m.box((-0.75 - tail, 0.92, 0.20), at=((-0.75 + tail) / 2, 0, FT), origin='b', mat="metal")
    m.box((1.25, 1.9, 0.42), at=(xp, 0, FT + 0.12), origin='b')
    m.box((0.85, 0.85, 0.9), at=(xp, 0, FT + 0.5), origin='b', taper=(0.85, 0.85))
    m.cyl(0.40, zt - FT - 1.3, axis='Z', at=(xp, 0, (zt + FT + 1.2) / 2 - 0.05), segs=14)
    m.cyl(0.52, 0.14, axis='Z', at=(xp, 0, zt - 0.07), mat="dark", segs=16)
    x0, x1 = xp - 0.75, tail + 0.35
    m.box((x0 - x1, 2.4, 0.06), at=((x0 + x1) / 2, 0, FT + 0.20), origin='b', mat="metal")
    for s in (1, -1):
        m.box((x0 - x1, 0.05, 0.16), at=((x0 + x1) / 2, s * 1.21, FT + 0.12), origin='b', mat="trim")
        m.box((1.7, 0.66, 0.72), at=(x0 - 1.0, s * 0.86, FT + 0.26), origin='b')
        m.box((1.6, 0.56, 0.03), at=(x0 - 1.0, s * 0.86, FT + 0.98), origin='b', mat="metal")
    m.cyl(0.36, 2.0, axis='X', at=(x0 - 3.0, 0.72, FT + 0.64), mat="white", segs=12)             # water tank
    for y in (-0.24, 0.24):                                                                        # pumping cylinders
        m.cyl(0.13, 4.0, axis='X', at=(tail + 1.9, y, FT + 0.48), mat="metal", segs=8)
    m.pipe([(tail - 0.15, -0.55, FT + 0.35), (tail + 0.6, -0.95, FT + 0.42), (x0 - 2.0, -0.95, FT + 0.42), (x0 + 0.05, -0.62, FT + 0.6),
            (xp - 0.42, -0.42, FT + 0.75), (xp - 0.36, -0.40, zt - 0.1)], 0.075, mat="trim", segs=6)
    # receiving hopper
    xh = tail - 0.45
    m.box((0.85, 1.5, 0.62), at=(xh, 0, 0.78), origin='b', mat="metal", taper=(1.35, 1.38))
    m.box((1.24, 2.12, 0.10), at=(xh, 0, 1.38), origin='b')
    for i in range(7):
        m.box((0.03, 1.94, 0.04), at=(xh - 0.45 + 0.15 * i, 0, 1.48), origin='b', mat="dark")
    m.box((0.05, 2.1, 0.32), at=(xh - 0.58, 0, 1.08), mat="accent")
    tail_lamps(m, xh - 0.62, 0.78, 1.0, 1.0, 1.24)
    # rest for the folded boom
    for s in (1, -1):
        m.beam((tail + 0.55, s * 0.62, FT + 0.2), (tail + 0.55, s * 0.62, 3.05), 0.10, mat="accent", up=(1, 0, 0))
    m.box((0.16, 1.4, 0.10), at=(tail + 0.55, 0, 3.08), mat="accent")
    v.commit("deck", m)
    for x, sp in ((-4.42, 6.2), (tail + 0.30, 5.0)):
        v.add(outrigger(span=sp, extend=1.0 if work else 0.0, mount_z=0.74, width=2.45, pad=0.5, gap=0.9, stow_clear=0.35),
              at=(x, 0, 0.74), name="outrigger")
    # turret and boom, built with the turret at slew 0
    pz = 0.42
    sl = v.joint("slew", "yaw", at=(xp, 0, zt), min=-185, max=185, rate=10)
    m = b.buf()
    m.cyl(0.50, 0.12, axis='Z', at=(0, 0, 0.06), segs=16)
    for y in (PUMP["y"][0] - 0.30, PUMP["y"][0] + 0.30):
        m.extrude([(-0.42, 0.1), (0.48, 0.1), (0.62, -0.42), (0.40, -0.42), (0.36, 0.02), (0.20, pz + 0.16), (-0.18, pz + 0.16)], 0.08,
                  plane='XZ', at=(0, y, 0))
    m.cyl(0.11, 0.78, axis='Y', at=(0, PUMP["y"][0], pz), mat="metal", segs=10)
    m.cyl(0.09, 0.70, axis='Y', at=(0.50, PUMP["y"][0], -0.33), mat="metal", segs=8)
    v.commit("turret", m, parent=sl)
    names = ("boom", "stick", "arm", "arm2")
    lims = ((74, 85), (-66.5, -55), (-36.5, -25), (-38.5, -25)) if work else ((0, 86), (-179.6, 5), (-179.6, 5), (-179.6, 5))
    par, at = sl, (0, PUMP["y"][0], pz)
    dep = (0.50, 0.42, 0.34, 0.26)
    wid = (0.40, 0.36, 0.30, 0.24)
    axis_z = (0.0, 0.0, 0.25, 0.0)                       # section 3 stacks on 2 when folded, so its hinge is offset
    y_prev = 0.0
    for i, n in enumerate(names):
        j = v.joint(n, "pitch", at=at, rot=(0, -A[n], 0), parent=par, min=lims[i][0], max=lims[i][1], rate=(8, 12, 14, 16)[i])
        if i == 0:
            v.ram("ram_boom", (xp, zt + pz), (xp + 0.50, zt - 0.33), (2.4, -0.30), A["boom"], (0, 86), 0.12, sl, j, ys=(PUMP["y"][0],))
        L, az, d, w = PUMP["L"][i], axis_z[i], dep[i], wid[i]
        d2 = (dep + (0.2,))[i + 1]
        m = b.buf()
        m.loft([[(x, sy * w / 2, az + sz * h / 2) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                for x, h in ((-0.12 if az == 0 else 0.10, d * 0.85), (0.7, d), (L * 0.7, (d + d2) / 2), (L - (0.12 if i != 1 else -0.10), d2 * 0.95))])
        m.cyl(0.10, w + 0.16, axis='Y', at=(0, 0, 0), mat="metal", segs=10)
        if i == 2:                                       # goose-neck lugs of the offset hinge
            m.extrude([(-0.14, -0.10), (0.14, -0.10), (0.55, az), (0.10, az + 0.1)], w - 0.04, plane='XZ', mat="metal")
        if i == 1:
            m.extrude([(L - 0.14, -0.35), (L + 0.14, -0.35), (L + 0.10, 0), (L - 0.55, 0)], w - 0.06, plane='XZ', mat="metal")
        if i in (0, 2):                                  # side knuckle to the neighbour
            yk = PUMP["y"][i + 1] - PUMP["y"][i]
            m.cyl(0.14, abs(yk) + 0.30, axis='Y', at=(L, yk / 2, az), mat="metal", segs=10)
        if i == 0:
            m.box((0.34, w + 0.04, 0.16), at=(2.4, 0, -0.30), mat="metal")
        # folding cylinder and rocker on the back of the section, delivery pipe along its outer side
        if i < 3:
            zc = az + d / 2 + 0.03 if i != 1 else az - d / 2 - 0.03
            if i != 1:
                m.tube((L * 0.45, 0, zc), (L * 0.72, 0, zc), 0.075, mat="body", segs=8)
                m.tube((L * 0.72, 0, zc), (L - 0.45, 0, zc), 0.045, mat="metal", segs=8)
                m.beam((L - 0.45, 0, zc), (L, 0, az), 0.12, 0.07, mat="metal", up=(0, 1, 0))
        yo = (1 if PUMP["y"][i] > 0 else -1) * (w / 2 + 0.085)
        m.tube((0.05, yo, az), (L, yo, az), 0.065, mat="trim", segs=6)
        for k in range(4):
            x = 0.5 + (L - 1.0) * k / 3
            m.box((0.08, 0.12, 0.17), at=(x, yo - (0.02 if yo > 0 else -0.02), az), mat="dark")
        if i == 3:                                       # end hose
            m.pipe([(L, yo, 0), (L + 0.35, yo * 0.3, 0)], 0.065, mat="trim", segs=6)
            hose = [(L + 0.35, yo * 0.3, 0), (L + 1.1, 0, -0.05), (L + 2.4, 0, -0.32)] if work else \
                [(L + 0.35, yo * 0.3, 0), (L + 0.62, 0, -0.06), (L + 0.62, 0, -0.26), (L + 0.25, 0, -0.34), (L - 1.7, 0, -0.26)]
            m.pipe(hose, 0.085, mat="dark", segs=7)
        v.commit(n + "_section", m, parent=j)
        if i == 3:
            v.point("tip", hose[-1], parent=j)
        else:
            at = (L, PUMP["y"][i + 1] - PUMP["y"][i], az if i != 1 else -0.25)
        par = j
    sl.matrix_basis = xform((xp, 0, zt), (0, 0, A["slew"]))
    v.finish(x0=xh - 0.62, x1=mx.x)


# ----------------------------------------------------------------------------------------------
def _logs(m, x0, x1, w, z, rows, r=0.19, seed=1):
    """Stack of logs between two rows of stakes; ends in fresh timber."""
    n0 = int(w / (2 * r))
    h = r * 1.74
    for k in range(rows):
        n = n0 - (k % 2)
        for i in range(n):
            q = ((i * 7 + k * 13 + seed * 5) % 10) / 10
            rr = r * (0.86 + 0.14 * q)
            y = (i - (n - 1) / 2) * 2 * r
            a, c = x0 + 0.25 * q, x1 - 0.25 * ((q * 3.7) % 1)
            zz = z + r + k * h
            m.tube((a, y, zz), (c, y, zz), rr, mat="bark", segs=7)
            for x, s in ((a, -1), (c, 1)):
                m.cyl(rr * 0.92, 0.02, axis='X', at=(x + s * 0.004, y, zz), mat="timber", segs=7, smooth=False)
    return z + r * 2 + (rows - 1) * h


@vehicle("Truck.Logging", show=[{}, dict(slew=100.0, boom=38.0, stick=-70.0, load=False)])
def truck_logging(b, load=True, slew=0.0, boom=9.0, stick=-171.0, steer=0.0):
    """Timber lorry: bonneted 6x4 with three log bunks and a loader crane at the tail that rests on its load.
    Rig: slew (yaw; 0 = forward over the load = travel), boom (pitch 9..75), stick (pitch relative to the boom,
    -171 folded .. -10), bucket (pitch of the grapple: it hangs plumb when bucket = -(boom + stick)), tip, cargo (a log in
    the grapple)."""
    v = _Veh(b)
    wb, ro = 5.6, 2.35
    cc, (mn, mx) = _cabchassis(v, config="6x4", cab="conventional", wheelbase=wb, rear_overhang=ro, steer=steer)
    tail, xb = -wb - ro, sock(cc, "body").x - 0.15
    zd = FT + 0.16
    xc = tail + 0.35                                     # crane column
    m = b.buf()
    for s in (1, -1):
        m.box((xb - tail, 0.12, 0.16), at=((xb + tail) / 2, s * 0.36, FT), origin='b', mat="metal")
    # headboard and bunks
    m.box((0.08, 2.4, 0.5), at=(xb, 0, zd), origin='b')
    for i in range(7):
        m.box((0.06, 0.07, 1.95), at=(xb, -1.14 + 0.38 * i, zd), origin='b')
    m.box((0.09, 2.4, 0.09), at=(xb, 0, zd + 1.95), origin='b', mat="accent")
    bx1 = xc + 0.75
    zs = 1.72
    for x in (xb - 0.75, (xb + bx1) / 2, bx1 + 0.35):
        m.box((0.20, 2.5, 0.20), at=(x, 0, zd), origin='b')
        for s in (1, -1):
            m.beam((x, s * 1.18, zd + 0.1), (x, s * 1.22, zd + 0.2 + zs), 0.10, mat="body", up=(1, 0, 0))
            m.beam((x, s * 1.22, zd + 0.05 + zs), (x, s * 1.22, zd + 0.2 + zs), 0.12, mat="accent", up=(1, 0, 0))
    ztop = zd + 0.2
    if load:
        l = b.buf()
        ztop = _logs(l, bx1 - 0.15, xb - 0.12, 2.28, zd + 0.2, 5)
        for x in (xb - 1.6, bx1 + 1.2):
            l.pipe([(x, -1.17, zd + 0.3), (x, -1.13, ztop - 0.15), (x, -0.9, ztop + 0.03), (x, 0.9, ztop + 0.03), (x, 1.13, ztop - 0.15), (x, 1.17, zd + 0.3)],
                   0.03, mat="accent", segs=4)
        b.rig(v.commit("logs", l), name="heap")
    # crane column on the tail with its stabilisers
    zt, pz = 2.55, 1.15
    m.box((0.6, 2.3, 0.26), at=(xc, 0, FT + 0.02), origin='b', mat="metal")
    for s in (1, -1):
        m.box((0.22, 0.22, 0.85), at=(xc, s * 1.08, 0.55), origin='b')
        m.box((0.36, 0.36, 0.05), at=(xc, s * 1.05, 0.46), mat="dark")
    m.box((0.55, 0.55, 0.5), at=(xc, 0, FT + 0.25), origin='b', taper=(0.8, 0.8))
    m.cyl(0.21, zt - FT - 0.6, axis='Z', at=(xc, 0, (zt + FT + 0.6) / 2), segs=10)
    v.commit("bunks", m)
    sl = v.joint("slew", "yaw", at=(xc, 0, zt), min=-200, max=200, rate=35)
    m = b.buf()
    m.cyl(0.27, 0.22, axis='Z', at=(0, 0, 0.11), mat="dark", segs=12)
    m.box((0.34, 0.34, pz - 0.05), at=(0, 0, 0.2), origin='b', taper=(0.9, 0.9))
    m.box((0.30, 0.44, 0.18), at=(0.28, 0, 0.30), mat="dark")
    m.cyl(0.08, 0.5, axis='Y', at=(0, 0, pz), mat="metal", segs=8)
    m.box((0.6, 0.55, 0.06), at=(-0.45, 0.42, 0.45), mat="dark")                                 # operator's high seat
    m.box((0.08, 0.5, 0.6), at=(-0.72, 0.42, 0.78), mat="dark")
    m.box((0.45, 0.5, 0.12), at=(-0.46, 0.42, 0.55), mat="trim")
    v.commit("column", m, parent=sl)
    L1, L2 = 3.7, 3.4
    bo = v.joint("boom", "pitch", at=(0, 0, pz), rot=(0, -boom, 0), parent=sl, min=6, max=75, rate=25)
    m = b.buf()
    m.loft([[(x, sy * 0.13, z + sz * h / 2) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for x, z, h in ((-0.15, 0, 0.30), (0.5, 0.06, 0.36), (L1 - 0.6, 0.06, 0.26), (L1 + 0.12, 0, 0.24))])
    m.cyl(0.08, 0.40, axis='Y', at=(L1, 0, 0), mat="metal", segs=8)
    m.pipe([(0.2, 0.16, 0.2), (L1 - 0.3, 0.16, 0.16)], 0.035, mat="dark", segs=5)
    v.commit("main_boom", m, parent=bo)
    v.ram("ram_boom", (xc, zt + pz), (xc + 0.30, zt + 0.30), (1.35, -0.12), boom, (6, 75), 0.08, sl, bo)
    st = v.joint("stick", "pitch", at=(L1, 0, 0), rot=(0, -stick, 0), parent=bo, min=-172, max=-10, rate=40)
    m = b.buf()                                          # the stick folds beside the boom
    y2 = -0.27
    m.box((0.26, 0.34, 0.26), at=(0, y2 / 2 - 0.02, 0))
    m.loft([[(x, y2 + sy * 0.10, sz * h / 2) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for x, h in ((-0.12, 0.24), (0.5, 0.26), (L2 * 0.62, 0.22))])
    m.box((L2 * 0.42, 0.14, 0.14), at=(L2 * 0.79, y2, 0), mat="metal")
    m.tube((0.3, y2, 0.17), (L2 * 0.6, y2, 0.17), 0.055, segs=6)
    m.cyl(0.07, 0.26, axis='Y', at=(L2, y2, 0), mat="metal", segs=8)
    v.commit("stick_section", m, parent=st)
    gr = v.joint("bucket", "pitch", at=(L2, y2, 0), rot=(0, boom + stick, 0), parent=st, min=-180, max=180, rate=120)
    m = b.buf()                                          # timber grapple, half open, hanging along -Z
    m.tube((0, 0, 0), (0, 0, -0.32), 0.05, mat="metal", segs=6)
    m.cyl(0.12, 0.16, axis='Z', at=(0, 0, -0.36), mat="dark", segs=8)
    m.box((0.26, 0.40, 0.14), at=(0, 0, -0.50), mat="metal")
    for s in (1, -1):
        pts = [(s * 0.14, -0.50), (s * 0.44, -0.66), (s * 0.50, -0.95), (s * 0.24, -1.20)]
        for x in (-0.10, 0.10):
            for p, q in zip(pts[:-1], pts[1:]):
                m.beam((x, p[0], p[1]), (x, q[0], q[1]), 0.05, 0.11, mat="accent", up=(1, 0, 0))
    v.commit("grapple", m, parent=gr)
    if not load:
        m = b.buf()
        m.tube((-1.9, 0, -0.93), (1.9, 0, -0.93), 0.21, mat="bark", segs=8)
        for s in (1, -1):
            m.cyl(0.19, 0.02, axis='X', at=(s * 1.904, 0, -0.93), mat="timber", segs=8, smooth=False)
        b.rig(v.commit("log", m, parent=gr), name="cargo")
    v.point("tip", (0, 0, -1.2), parent=gr)
    sl.matrix_basis = xform((xc, 0, zt), (0, 0, slew))
    v.finish(x0=mn.x, x1=mx.x)


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.CarCarrier", show=[{}, dict(articulation=20.0)])
def truck_car_carrier(b, load=True, articulation=0.0, steer=0.0):
    """Car transporter: low-cab tractor and a two-deck trailer with five cars.  Rig: hitch (yaw of the trailer), ramp (pitch
    of the loading ramps, 8 up .. 118 on the ground)."""
    v = _Veh(b)
    cc, (mn, mx) = _cabchassis(v, config="4x2", cab="low", tractor=True, steer=steer)
    kp = sock(cc, "fifth_wheel")
    h = v.joint("hitch", "yaw", at=tuple(kp), rot=(0, 0, articulation), min=-75, max=75)
    g = -kp.z                                            # ground in trailer space
    d = 0.86
    m = b.buf()
    xf, xw, xr = 1.35, -2.35, -12.2
    z_low, z_up = g + 0.98, g + 2.72
    yo = 1.24
    axl = [-8.6, -9.6]
    # gooseneck, lower deck (two wheel tracks and side beams), upper deck
    m.box((3.0, 1.1, 0.16), at=(-0.55, 0, 0.02), origin='b', mat="metal")
    for s in (1, -1):
        m.beam((xf - 0.35, s * 0.5, 0.12), (xw - 0.2, s * 0.5, 0.12), 0.12, 0.26, mat="body")
        m.beam((xw - 0.1, s * 0.62, 0.12), (xw - 0.5, s * 0.95, z_low - 0.12), 0.14, 0.26, mat="body")
        m.box((xw - 0.3 - xr, 0.10, 0.34), at=((xw - 0.3 + xr) / 2, s * (yo - 0.04), z_low - 0.24), origin='b')
        m.box((xw - 0.4 - xr, 0.62, 0.06), at=((xw - 0.4 + xr) / 2, s * 0.72, z_low - 0.06), origin='b', mat="metal")
        m.box((xf - xr, 0.10, 0.24), at=((xf + xr) / 2, s * (yo - 0.04), z_up - 0.20), origin='b')
        m.box((xf - xr, 0.62, 0.05), at=((xf + xr) / 2, s * 0.72, z_up - 0.05), origin='b', mat="metal")
        m.box((xf - xr, 0.03, 0.05), at=((xf + xr) / 2, s * (yo - 0.02), z_up + 0.62), mat="accent")
        for i in range(7):
            x = xf - 0.1 - (xf - xr - 0.2) * i / 6
            m.box((0.05, 0.05, 0.62), at=(x, s * (yo - 0.02), z_up), origin='b', mat="accent")
        # posts and lifting screws
        for x in (xf - 0.25, xw - 0.45, -7.4, xr + 0.12):
            z0 = 0.12 if x > xw else z_low - 0.2
            m.beam((x, s * (yo - 0.02), z0), (x, s * (yo - 0.02), z_up - 0.1), 0.15, mat="trim", up=(1, 0, 0))
        m.beam((-5.0, s * (yo - 0.02), z_low), (-7.3, s * (yo - 0.02), z_up - 0.2), 0.10, mat="trim", up=(0, 1, 0))
        m.beam((-5.0, s * (yo - 0.02), z_low), (xw - 0.55, s * (yo - 0.02), z_up - 0.2), 0.10, mat="trim", up=(0, 1, 0))
        # guards over the wheels
        m.box((2.3, 0.52, 0.05), at=(-9.1, s * 0.98, g + d + 0.07), mat="body")
        for x in (-7.92, -10.28):
            m.box((0.05, 0.52, 0.30), at=(x, s * 0.98, g + d - 0.05), mat="dark")
    m.box((0.12, 2 * yo, 0.7), at=(xf - 0.2, 0, 0.1), origin='b')
    for i in range(9):
        x = -2.8 - (-2.8 - xr - 0.3) * i / 8
        m.box((0.12, 2 * yo - 0.1, 0.12), at=(x, 0, z_low - 0.16), mat="metal")
    for i in range(10):
        x = xf - 0.3 - (xf - xr - 0.6) * i / 9
        m.box((0.12, 2 * yo - 0.1, 0.12), at=(x, 0, z_up - 0.13), mat="metal")
    m.box((0.10, 2 * yo, 0.24), at=(xr - 0.02, 0, z_low - 0.24), mat="metal")
    tail_lamps(m, xr - 0.06, 0.85, 1.15, z_low - 0.33, z_low - 0.15)
    v.commit("trailer", m, parent=h)
    for i, x in enumerate(axl):
        v.add(axle_trailer(dual=False, d=d, w=0.36), at=(x, 0, g + d / 2), name=f"axle_{i + 1}", parent=h)
    v.add(landing_gear(extended=False), at=(xw + 0.35, 0, -0.02), name="landing", parent=h)
    r = v.joint("ramp", "pitch", at=(xr - 0.05, 0, z_low), rot=(0, -8, 0), parent=h, min=8, max=118, rate=20)
    m = b.buf()
    for s in (1, -1):
        m.box((0.05, 0.56, 1.45), at=(-0.03, s * 0.72, 0.02), origin='b', mat="metal")
        for i in range(5):
            m.box((0.07, 0.56, 0.04), at=(-0.05, s * 0.72, 0.2 + 0.28 * i), mat="accent" if i % 2 else "dark")
    v.commit("ramps", m, parent=r)
    if load:
        cars = [('estate', 'white', -4.95, z_low), ('hatch', 'red', -9.55, z_low + 0.14), ('hatch', 'trim', -0.85, z_up), ('estate', 'body', -5.4, z_up),
                ('hatch', 'white', -9.95, z_up)]
        for i, (st, mat, x, z) in enumerate(cars):
            kw = dict(wheels=True, lights=False)
            if st != 'hatch': kw['style'] = st
            if mat != 'body': kw['mat'] = mat
            v.add(car_body(**kw), at=(x, 0, z), name=f"car_{i + 1}", parent=h)
    v.finish(x0=kp.x + xr, x1=mx.x)


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Recovery", show=[{}, dict(boom=35.0, extend=1.8)])
def truck_recovery(b, boom=14.0, extend=0.0, tow=True, steer=0.0):
    """Recovery (tow) truck: low cab 4x2, side lockers, telescopic crane boom with hook, under-lift with a car on it.
    Rig: boom (pitch 8..55), extend (forward 0..2.5), lift (pitch of the under-lift, 0..12, carries the towed car `cargo`),
    tip."""
    v = _Veh(b)
    wb, ro = 4.4, 1.35
    cc, (mn, mx) = _cabchassis(v, config="4x2", cab="low", exhaust=False, wheelbase=wb, rear_overhang=ro, steer=steer)
    x0, x1 = -0.70, -wb - ro
    m = b.buf()
    hw = 1.24
    # locker body with a sloping deck
    ar = [(-wb, AZ, AZ + 0.10)]
    lower_body(m, [(x0, 0.62), (x0, 1.95), (-2.6, 1.95), (-3.1, 1.55), (x1, 1.42), (x1, 0.62)], 0.62, hw, ar)
    arch_trim(m, -wb, AZ, AZ + 0.10, hw - 0.005, a0=8, w=0.06, t=0.05, mat="metal")
    side_rect(m, x1, x0, 1.20, 1.36, hw, mat="trim", t=0.02)
    shutter(m, -1.75, x0 - 0.08, 0.72, 1.86, hw, mat="white")
    shutter(m, -2.75, -1.85, 0.72, 1.16, hw, mat="white")
    shutter(m, -3.65, -2.85, 0.72, 1.16, hw, mat="white")
    for i in range(8):
        end_rect(m, x1, 0.148 * i, 0.148 * (i + 1), 0.70, 1.02, mat="accent" if i % 2 else "red", t=-0.012)
    tail_lamps(m, x1, 0.92, 1.16, 1.08, 1.32)
    m.box((0.10, 2.3, 0.85), at=(x0 - 0.12, 0, 1.95), origin='b', mat="metal")                  # headache rack
    beacon_bar(m, x0 - 0.12, 2.80, w=2.1)
    # crane turret and winch
    xp, zp = -2.35, 2.35
    for s in (1, -1):
        m.extrude([(xp - 0.45, 1.9), (xp + 0.75, 1.9), (xp + 0.25, zp + 0.18), (xp - 0.2, zp + 0.18)], 0.10, plane='XZ', at=(0, s * 0.36, 0))
    m.cyl(0.20, 0.55, axis='Y', at=(xp + 0.55, 0, 2.12), mat="dark", segs=10)
    m.cyl(0.08, 0.95, axis='Y', at=(xp, 0, zp), mat="metal", segs=8)
    v.commit("body", m)
    # the boom points to the rear: everything on it hangs under an empty turned by 180 degrees
    back = b.rig(b.empty("aft", at=(xp, 0, zp), rot=(0, 0, 180), parent=v.root), name="aft")
    bo = v.joint("boom", "pitch", rot=(0, -boom, 0), parent=back, min=8, max=55, rate=15)
    L = 3.5
    m = b.buf()
    m.box((L + 0.2, 0.34, 0.40), at=(L / 2 - 0.1, 0, 0.02))
    m.box((0.12, 0.40, 0.46), at=(L, 0, 0.02), mat="accent")
    m.box((0.3, 0.4, 0.12), at=(1.6, 0, -0.22), mat="metal")
    v.commit("boom", m, parent=bo)
    _cylinder(b, "ram_boom", (xp - 0.62, 1.72), (xp - _rot((1.6, -0.22), boom)[0], zp + _rot((1.6, -0.22), boom)[1]), 0.08,
              [hypot(0.62 - _rot((1.6, -0.22), a)[0], zp - 1.72 + _rot((1.6, -0.22), a)[1]) for a in range(8, 56, 4)], v.root, bo)
    ex = v.joint("extend", "forward", at=(extend, 0, 0), parent=bo, min=0, max=2.5, rate=0.8)
    m = b.buf()
    m.box((L, 0.25, 0.29), at=(L / 2 + 0.35, 0, 0.02), mat="white")
    m.box((0.34, 0.34, 0.36), at=(L + 0.28, 0, 0.0), mat="metal")
    m.cyl(0.17, 0.10, axis='Y', at=(L + 0.36, 0, 0.08), mat="dark", segs=10)
    v.commit("boom_inner", m, parent=ex)
    # hook: tucked under the boom head
    m = b.buf()
    m.tube((0, 0, 0.0), (0, 0, -0.30), 0.02, mat="dark", segs=4)
    m.box((0.14, 0.12, 0.18), at=(0, 0, -0.36), mat="accent")
    m.pipe([(0, 0, -0.45), (0.07, 0, -0.55), (0, 0, -0.64), (-0.08, 0, -0.58)], 0.03, mat="metal", segs=5)
    v.commit("hook", m, at=(L + 0.42, 0, -0.05), rot=(0, boom, 0), parent=ex)
    v.point("tip", (L + 0.42, 0, -0.4), parent=ex)
    # under-lift: a car hangs by its front wheels
    a2 = b.rig(b.empty("aft2", at=(x1 + 0.25, 0, 0.72), rot=(0, 0, 180), parent=v.root), name="aft2")
    li = v.joint("lift", "pitch", parent=a2, min=0, max=12, rate=8)
    m = b.buf()
    m.box((0.2, 0.26, 0.5), at=(0, 0, 0.06), mat="metal")
    m.box((1.9, 0.20, 0.18), at=(0.95, 0, -0.22), mat="metal")
    m.box((0.16, 1.75, 0.14), at=(1.80, 0, -0.22), mat="accent")
    for s in (1, -1):
        m.box((0.75, 0.10, 0.10), at=(2.05, s * 0.60, -0.20), mat="accent")
        m.box((0.75, 0.10, 0.10), at=(2.05, s * 0.88, -0.20), mat="accent")
    v.commit("underlift", m, parent=li)
    if tow:                                              # nose up 6 degrees, rear wheels on the ground
        c = car_body(wheels=True, lights=False, mat="white")
        xa, xr = car_axles('hatch')
        t = 6.5
        q = _rot((xr, CAR_R), t)
        zc = CAR_R - q[1] - 0.72
        b.rig(b.add(c, at=(2.12 + _rot((xa, 0), t)[0], 0, zc), rot=(0, -t, 180), parent=li, name="towed"), name="cargo")
    v.finish(x0=x1, x1=mx.x)


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Sweeper", show=[{}])
def truck_sweeper(b, steer=0.0):
    """Street sweeper: low cab 4x2, stainless hopper body, suction nozzles and rotating brooms between the axles, water
    tank.  Rig: fan, fan2 (yaw: the two side brooms, no limits), dust (at the brooms)."""
    v = _Veh(b)
    wb, ro = 3.9, 1.7
    cc, (mn, mx) = _cabchassis(v, config="4x2", cab="low", exhaust=False, wheelbase=wb, rear_overhang=ro, steer=steer)
    x0, x1 = -0.68, -wb - ro - 0.15
    m = b.buf()
    hw = 1.18
    ring = lambda x, z0, z: [(x, -hw, z0), (x, hw, z0), (x, hw, z - 0.24), (x, hw - 0.24, z), (x, -hw + 0.24, z), (x, -hw, z - 0.24)]
    m.loft([ring(x1 + 0.25, 1.15, 2.05), ring(x0, 1.15, 2.05)])
    top = lambda x, z: ring(x, 2.05, z)
    m.loft([top(x1, 2.35), top(-4.3, 3.0), top(-1.6, 3.0), top(x0, 2.70)], mat="white")
    for s in (1, -1):
        m.extrude([(x0 - 0.12, 1.3), (x0 - 0.12, 1.95), (-1.95, 1.95), (-1.95, 1.3)], 0.03, plane='XZ', at=(0, s * hw, 0), mat="metal")
        for x in (-2.75, -3.55, -4.35):
            m.box((0.07, 0.05, 1.50), at=(x, s * hw, 1.2), origin='b', mat="metal")
        side_rect(m, x1 + 0.35, -2.0, 1.55, 1.75, hw, mat="trim", sides=(s,))
        m.box((-2.0 - x1 - 0.3, 0.05, 0.10), at=((-2.0 + x1 + 0.3) / 2, s * hw, 1.2), mat="metal")
    m.box((0.06, 2 * hw - 0.2, 1.25), at=(x1 + 0.12, 0, 1.65), rot=(0, -12, 0), mat="metal")     # tailgate door
    m.box((1.0, 1.5, 0.22), at=(-2.6, 0, 2.99), origin='b', mat="metal", taper=(0.9, 0.9))         # fan outlet
    for i in range(4):
        m.box((0.05, 1.3, 0.04), at=(-2.25 - 0.23 * i, 0, 3.21), origin='b', mat="dark")
    for i in range(6):                                  # chevrons under the tailgate
        end_rect(m, x1 + 0.24, 0.16 * i, 0.16 * (i + 1), 0.90, 1.14, mat="accent" if i % 2 else "red", t=-0.03)
    m.pipe([(-2.9, 0.86, 3.04), (-4.35, 0.86, 3.04), (x1 - 0.02, 0.86, 2.50), (x1 - 0.12, 0.86, 2.2), (x1 - 0.02, 0.86, 1.45)], 0.11, mat="dark", segs=8)  # hand suction hose
    for x, z in ((-3.3, 3.04), (-4.1, 3.04), (x1 - 0.09, 2.0)):
        m.box((0.10, 0.32, 0.32), at=(x, 0.86, z), mat="accent")
    beacon_bar(m, -4.0, 3.0, w=1.2)
    tail_lamps(m, x1 + 0.22, 0.9, 1.1, 1.2, 1.5)
    m.box((0.2, 2.3, 0.18), at=(-wb - ro - 0.05, 0, 0.75), mat="accent")
    # suction gear between the axles
    xs = -1.75
    for s in (1, -1):
        m.box((0.55, 0.70, 0.20), at=(xs - 0.55, s * 0.72, 0.10), origin='b', mat="accent", taper=(0.8, 0.8))
        m.pipe([(xs - 0.55, s * 0.72, 0.30), (xs - 0.45, s * 0.80, 0.75), (xs - 0.25, s * 0.85, 1.2)], 0.15, mat="dark", segs=8)
        m.beam((xs + 0.55, s * 0.55, 0.80), (xs + 0.15, s * 1.0, 0.52), 0.10, mat="metal")
    m.tube((-2.9, -0.9, 0.26), (-2.55, 0.9, 0.26), 0.20, mat="accent", segs=10)                   # cross broom
    v.commit("body", m)
    for s, n in ((1, "fan"), (-1, "fan2")):
        j = v.joint(n, "yaw", at=(xs + 0.12, s * 1.08, 0.0), rate=300)
        d = b.buf()
        d.cyl(0.10, 0.16, axis='Z', at=(0, 0, 0.44), mat="dark", segs=8)
        d.cyl(0.24, 0.07, axis='Z', at=(0, 0, 0.33), mat="metal", segs=8, smooth=False)
        for i in range(12):                              # tufts: it is seen to turn
            a = 2 * pi * i / 12
            d.beam((0.20 * cos(a), 0.20 * sin(a), 0.30), (0.42 * cos(a + 0.15), 0.42 * sin(a + 0.15), 0.02), 0.13, 0.05,
                   mat="accent" if i % 2 else "dark")
        v.commit(n, d, parent=j)
    v.point("dust", (xs, 1.1, 0.1))
    v.finish(x0=x1, x1=mx.x)


# ==============================================================================================
# tower crane
# ==============================================================================================
@vehicle("Crane.Tower", show=[{}, dict(height=30.0, jib=36.0, slew=70.0)])
def crane_tower(b, height=40.0, jib=46.0, slew=0.0, trolley=26.0, drop=22.0, load=True):
    """Hammerhead tower crane on a concrete base: lattice mast, slewing head with cabin, A-frame and pendants, lattice jib,
    counter-jib with winch and ballast.  height = mast top above ground, jib = tip radius.
    ORIGIN: ground, slew axis; the jib points to +X at slew 0.
    Rig: slew (yaw, no limits), trolley (forward 8 .. jib-3: the load clears mast and base), hoist (up: height of the hook block below the trolley,
    -2.5 .. just above the ground), cargo (steel under the hook), tip (hook)."""
    v = _Veh(b)
    H = float(height)
    m = b.buf()
    m.box((6.4, 6.4, 0.9), at=(0, 0, -0.5), origin='b', mat="concrete")
    m.box((4.0, 4.0, 0.5), at=(0, 0, 0.4), origin='b', mat="concrete", taper=(0.9, 0.9))
    w = 1.9
    n = int(round((H - 1.0) / 2.6))
    m.truss((0, 0, 0.9), (0, 0, H), w, w, bays=n, chord=0.19, brace=0.085, up=(1, 0, 0))
    for i in range(1, n, 3):                             # section flanges, ladder landings
        z = 0.9 + (H - 0.9) * i / n
        m.box((w - 0.1, w * 0.5, 0.05), at=(0, w * 0.22 * (1 if i % 2 else -1), z), mat="metal")
    for y in (-0.2, 0.2):
        m.tube((0.55, y, 0.9), (0.55, y, H), 0.03, mat="metal", segs=4)
    # climbing collar and fixed ring
    m.box((w + 0.35, w + 0.35, 0.18), at=(0, 0, H - 0.1), mat="metal")
    m.cyl(1.05, 0.35, axis='Z', at=(0, 0, H + 0.17), mat="dark", segs=20)
    m.box((0.9, 0.55, 1.9), at=(2.65, 2.45, 0.4), origin='b', mat="trim")                           # switch cabinet
    m.box((0.95, 0.6, 0.06), at=(2.65, 2.45, 2.3), origin='b', mat="white")
    v.commit("mast", m)
    v.light("base", "wall", (1.3, 0, 7.0), pitch=-70)

    sl = v.joint("slew", "yaw", at=(0, 0, H + 0.35), rot=(0, 0, slew), rate=4)
    zj, hj, wj = 1.55, 1.55, 1.35                        # jib: bottom chords at zj
    m = b.buf()
    m.box((2.3, 2.3, 0.25), at=(0, 0, 0), origin='b', mat="metal")
    m.box((1.8, 1.7, 1.6), at=(0, 0, 0.25), origin='b', taper=(0.95, 0.95))
    m.box((3.0, 1.0, 0.08), at=(0.9, -1.45, 0.1), origin='b', mat="metal")                        # cabin platform
    m.handrail([(-0.5, -1.9, 0.18), (0.8, -1.9, 0.18)], h=1.0, post_every=0.7)
    # tower head
    za = 9.0
    for s in (1, -1):
        m.beam((0.85, s * 0.62, 1.8), (0.0, s * 0.18, za), 0.17, mat="body", up=(1, 0, 0))
        m.beam((-0.85, s * 0.62, 1.8), (0.0, s * 0.18, za), 0.17, mat="body", up=(1, 0, 0))
        for k in range(4):
            t0, t1 = k / 4, (k + 1) / 4
            f = lambda t, e: (e * 0.85 * (1 - t), s * (0.62 - 0.44 * t), 1.8 + (za - 1.8) * t)
            m.beam(f(t0, 1), f(t1, -1), 0.07, mat="body", up=(0, 1, 0))
            if k < 3:
                m.beam(f(t1, 1), f(t1, -1), 0.07, mat="body", up=(0, 1, 0))
    m.box((0.35, 0.6, 0.4), at=(0, 0, za), mat="metal")
    m.box((0.18, 0.18, 0.25), at=(0, 0, za + 0.2), origin='b', mat="beacon")
    # jib and counter-jib
    x0 = 0.95
    m.truss((x0, 0, zj + hj / 2), (jib, 0, zj + hj / 2), wj, hj, w1=wj, h1=1.0, bays=int((jib - x0) / 1.7), chord=0.13, brace=0.06, section='tri')
    m.box((0.4, wj + 0.1, 0.9), at=(jib + 0.1, 0, zj + 0.55), mat="accent")
    m.box((0.16, 0.16, 0.22), at=(jib + 0.1, 0, zj + 1.0), origin='b', mat="beacon")
    xb = -14.5
    for s in (1, -1):
        m.beam((-0.9, s * 0.62, zj), (xb, s * 0.62, zj), 0.16, 0.34, mat="body")
        m.handrail([(-1.2, s * 0.78, zj + 0.2), (xb + 0.2, s * 0.78, zj + 0.2)], h=1.0, post_every=2.2)
    m.box((13.2, 1.5, 0.05), at=(-7.8, 0, zj + 0.17), origin='b', mat="metal")
    for i in range(4):                                   # ballast slabs
        m.box((0.62, 1.9, 2.5), at=(xb + 0.5 + 0.68 * i, 0, zj - 2.0), origin='b', mat="concrete")
    m.box((2.6, 1.3, 0.5), at=(-8.6, 0, zj + 0.2), origin='b', mat="metal")
    m.cyl(0.42, 1.0, axis='Y', at=(-8.2, 0, zj + 0.95), mat="dark", segs=12)                      # hoist winch
    m.box((0.9, 1.2, 1.1), at=(-9.5, 0, zj + 0.55), origin='b', mat="white")
    m.box((1.5, 1.2, 1.7), at=(-5.0, 0, zj + 0.2), origin='b', mat="white")                       # electrics house
    m.box((0.04, 0.8, 1.2), at=(-4.24, 0, zj + 0.5), origin='b', mat="trim")
    # pendants
    top = (0, za + 0.05)
    for s in (1, -1):
        for x, z in ((0.40 * jib, zj + 1.40), (0.78 * jib, zj + 1.12)):
            m.tube((0.1, s * 0.12, top[1]), (x, s * 0.08, z), 0.05, mat="metal", segs=5)
        m.tube((-0.1, s * 0.15, top[1]), (xb + 1.6, s * 0.60, zj + 0.1), 0.05, mat="metal", segs=5)
    m.tube((-8.2, 0, zj + 1.35), (0, 0, za - 0.5), 0.03, mat="dark", segs=4)                      # hoist rope to the head
    m.tube((0, 0, za - 0.5), (3.0, 0, zj + 0.5), 0.03, mat="dark", segs=4)
    m.box((6.0, 0.04, 1.1), at=(-11.0, 0.86, zj + 0.35), origin='b', mat="trim")                  # plain name board
    m.box((6.0, 0.04, 1.1), at=(-11.0, -0.86, zj + 0.35), origin='b', mat="trim")
    for s in (1, -1):
        m.box((0.25, 0.3, 0.3), at=(1.6, s * 0.85, zj - 0.25), mat="lens")
    v.commit("head", m, parent=sl)
    v.add(cab_operator(style='crane'), at=(1.55, -1.45, 0.18), name="cab", parent=sl)
    v.light("jib_l", "mast", (1.8, 0.9, zj - 0.3), parent=sl, pitch=-72, cd=120000, range=H + 14, angle=40)
    # trolley, ropes, hook
    tz = zj - 0.12
    tr = v.joint("trolley", "forward", at=(trolley, 0, tz), parent=sl, min=8.0, max=jib - 3.0, rate=1.2)
    m = b.buf()
    for s in (1, -1):
        m.box((1.5, 0.14, 0.22), at=(0, s * (wj / 2 + 0.05), -0.05), mat="accent")
        for x in (-0.55, 0.55):
            m.cyl(0.13, 0.10, axis='Y', at=(x, s * (wj / 2 + 0.02), 0.16), mat="dark", segs=8)
    m.box((1.1, wj, 0.10), at=(0, 0, -0.15), mat="accent")
    m.box((0.7, 0.8, 0.05), at=(1.0, -0.35, -0.75), mat="metal")                                  # service basket
    m.handrail([(0.65, -0.75, -0.75), (1.35, -0.75, -0.75), (1.35, 0.05, -0.75)], h=0.7, t=0.04, post_every=0.7)
    v.commit("trolley", m, parent=tr)
    lo = -(H + 0.35 + tz - 3.2)
    drop = min(max(drop, 2.5), -lo)
    ho = v.joint("hoist", "up", at=(0, 0, -drop), parent=tr, min=lo, max=-2.5, rate=1.5)
    m = b.buf()
    m.box((0.85, 0.22, 0.42), at=(0, 0, 0.05), mat="accent")
    for x in (-0.28, 0.28):
        m.cyl(0.24, 0.28, axis='Y', at=(x, 0, 0.12), mat="dark", segs=10)
    m.cyl(0.10, 0.25, axis='Z', at=(0, 0, -0.28), mat="metal", segs=8)
    m.pipe([(0, 0, -0.38), (0.15, 0, -0.52), (0.11, 0, -0.72), (-0.07, 0, -0.76), (-0.16, 0, -0.64)], 0.05, mat="metal", segs=6)
    v.commit("hook", m, parent=ho)
    v.point("tip", (0, 0, -0.75), parent=ho)
    Tr = local_matrix(tr)
    rope = None
    for i, (x, y) in enumerate(((-0.35, 0.08), (0.35, -0.08))):
        v.point(f"rope_pin{i}", (x, y, 0.15), parent=ho)
        if rope is None:
            buf = b.buf()
            buf.tube((0, 0, 0), (1, 0, 0), 0.035, mat="dark", segs=5)
        rope = b.aimed(f"rope{i}", rope or buf, Tr @ Vector((x, y, -0.15)), Tr @ Vector((x, y, -drop + 0.15)), f"rope_pin{i}",
                       parent=tr, stretch=True)
    if load:                                             # bundle of steel on two slings
        m = b.buf()
        for k in range(2):
            for y in (-0.33, 0.0, 0.33):
                z = -2.55 + 0.26 * k
                for dz, t in ((0.0, 0.22), (0.20, 0.22)):
                    m.box((7.0, t, 0.03), at=(0, y, z + dz - 0.10), mat="trim")
                m.box((7.0, 0.03, 0.20), at=(0, y, z), mat="trim")
        for x in (-1.9, 1.9):
            m.box((0.12, 1.0, 0.04), at=(x, 0, -2.68), mat="hivis")
            for s in (1, -1):
                m.beam((x, s * 0.5, -2.68), (x, s * 0.47, -2.18), 0.08, 0.03, mat="hivis", up=(1, 0, 0))
                m.tube((x, s * 0.47, -2.18), (0, 0, -0.68), 0.025, mat="hivis", segs=4)
        b.rig(v.commit("steel", m, parent=ho), name="cargo")


# ==============================================================================================
# rollers and paver
# ==============================================================================================
def _hood(m, x0, x1, hw, z0, z1, slope=0.0, mat="body"):
    """Engine hood with chamfered shoulders between x0 < x1; slope lowers the x0 end."""
    c = 0.14
    ring = lambda x, z: [(x, -hw, z0), (x, hw, z0), (x, hw, z - c), (x, hw - c, z), (x, -hw + c, z), (x, -hw, z - c)]
    m.loft([ring(x0, z1 - slope), ring(x1, z1)], mat=mat)


@vehicle("Roller.Tandem", show=[{}, dict(steer=20.0)])
def roller_tandem(b, steer=0.0):
    """Articulated tandem asphalt roller (10 t): two smooth drums 1.7 m wide, glass cab, sprinkler bars.  4.8 x 1.9 x 3.0 m.
    ORIGIN: ground, at the articulation joint.  Rig: waist (yaw of the rear unit, +-35), drum, drum2 (pitch about the drum axles, no
    limits), beacon on the cab."""
    v = _Veh(b)
    d, w, xd = 1.3, 1.7, 1.75
    dr = drum_roller(d=d, w=w)
    wa = v.joint("waist", "yaw", rot=(0, 0, steer), min=-35, max=35, rate=15)
    for i, (par, s) in enumerate(((v.root, 1), (wa, -1))):
        m = b.buf()
        yoke = [(s * 0.25, 0.55), (s * 0.95, 0.55), (s * 1.05, 0.95), (s * 1.62, 0.95), (s * 1.66, 0.52), (s * 1.84, 0.52), (s * 1.88, 0.95),
                (s * 2.30, 1.02), (s * 2.36, 1.42), (s * 0.25, 1.42)]
        for y in (1, -1):
            m.extrude(yoke, 0.10, plane='XZ', at=(0, y * (w / 2 + 0.08), 0))
            m.cyl(0.20, 0.08, axis='Y', at=(s * xd, y * (w / 2 + 0.14), d / 2), mat="metal", segs=10)
        m.box((0.30, w + 0.24, 0.42), at=(s * 2.28, 0, 1.0), origin='b')
        m.box((0.75, w + 0.1, 0.80), at=(s * 0.62, 0, 0.55), origin='b')
        m.box((1.9, w + 0.10, 0.06), at=(s * 1.30, 0, 1.40), origin='b', mat="dark")
        m.tube((s * (xd + 0.72), -w / 2, 0.92), (s * (xd + 0.72), w / 2, 0.92), 0.04, mat="metal", segs=5)     # sprinkler bar
        m.box((0.05, w, 0.18), at=(s * (xd - 0.72), 0, 0.72), mat="dark")                                       # scraper
        for y in (1, -1):
            m.box((0.06, 0.28, 0.13), at=(s * 2.44, y * 0.68, 1.24), mat="lens" if s > 0 else "red")
        for k in range(6):
            end_rect(m, s * 2.43, 0.10 * k, 0.10 * (k + 1), 1.04, 1.14, mat="accent" if k % 2 else "dark", t=0.012 * s)
        if s > 0:
            m.box((1.05, 1.3, 0.42), at=(1.80, 0, 1.44), origin='b', mat="white", taper=(0.85, 0.92))     # water tank
            m.cyl(0.10, 0.08, axis='Z', at=(1.8, 0, 1.89), mat="dark", segs=8)
            m.cyl(0.32, 0.75, axis='Z', at=(0.0, 0, 0.90), mat="dark", segs=12)                              # hinge
            m.box((0.45, 0.5, 0.16), at=(0.20, 0, 1.18), mat="metal")
            m.box((0.45, 0.5, 0.16), at=(0.20, 0, 0.62), mat="metal")
        else:
            m.box((0.4, 0.5, 0.16), at=(-0.18, 0, 0.98), mat="metal")
            _hood(m, -2.35, -1.05, 0.72, 1.42, 2.05, slope=0.22)
            for y in (1, -1):
                m.box((0.85, 0.03, 0.34), at=(-1.70, y * 0.73, 1.48), origin='b', mat="dark")
            m.box((0.03, 0.95, 0.24), at=(-2.36, 0, 1.48), origin='b', mat="dark")
            m.tube((-1.35, 0.45, 2.0), (-1.35, 0.45, 2.45), 0.05, mat="metal", segs=6)
        v.commit("front" if s > 0 else "rear", m, parent=par)
        j = v.joint("drum" if s > 0 else "drum2", "pitch", at=(s * xd, 0, d / 2), parent=par, rate=90)
        v.add(dr, name="drum_" + str(i), parent=j)
    v.add(cab_operator(style='loader'), at=(0.42, 0, 1.44), scale=(0.80, 0.95, 0.72), name="cab")
    _roof(v, (0.42, 0, 1.44), (0.80, 0.95, 0.72), 'loader')
    m = b.buf()
    m.cyl(0.09, 0.15, axis='Z', at=(0.1, 0.4, 1.44 + 1.72), mat="beacon", segs=8)
    v.commit("beacon", m)
    v.point("smoke", (-1.35, 0.45, 2.5), parent=wa, rate=0.15)
    v.light("front", "head", (2.5, 0, 1.24), pitch=-10, range=18)


@vehicle("Roller.Soil", show=[{}, dict(steer=20.0)])
def roller_soil(b, steer=0.0):
    """Single-drum soil compactor (13 t): smooth drum 2.1 m wide in front, tractor unit with cab on big tyres behind the hinge.
    5.9 x 2.3 x 3.0 m.  ORIGIN: ground, at the articulation joint.
    Rig: waist (yaw of the tractor unit, +-35), drum (pitch, no limits)."""
    v = _Veh(b)
    d, w, xd = 1.5, 2.1, 1.75
    m = b.buf()
    for y in (1, -1):
        m.box((2.45, 0.16, 0.42), at=(1.62, y * (w / 2 + 0.12), 0.60), origin='b')
        m.cyl(0.24, 0.10, axis='Y', at=(xd, y * (w / 2 + 0.02), d / 2), mat="metal", segs=10)
        m.box((0.05, 0.3, 0.14), at=(2.98, y * 0.80, 0.90), mat="lens")
    m.box((0.26, w + 0.40, 0.42), at=(2.80, 0, 0.60), origin='b')
    m.box((0.42, w + 0.40, 0.55), at=(0.52, 0, 0.55), origin='b')
    m.box((0.05, w - 0.1, 0.10), at=(xd + 0.80, 0, 0.56), mat="dark")
    m.box((0.05, w - 0.1, 0.10), at=(xd - 0.80, 0, 0.56), mat="dark")
    m.cyl(0.24, 0.72, axis='Z', at=(0, 0, 0.80), mat="dark", segs=12)
    for z in (0.58, 1.02):
        m.box((0.5, 0.42, 0.12), at=(0.18, 0, z), mat="metal")
    for k in range(8):
        end_rect(m, 2.93, 0.145 * k, 0.145 * (k + 1), 0.64, 0.76, mat="accent" if k % 2 else "dark", t=0.012)
    v.commit("front", m)
    j = v.joint("drum", "pitch", at=(xd, 0, d / 2), rate=90)
    v.add(drum_roller(d=d, w=w), name="drum", parent=j)
    wa = v.joint("waist", "yaw", rot=(0, 0, steer), min=-35, max=35, rate=15)
    td, tw, xa = 1.5, 0.55, -1.55
    v.add(axle_em(track=1.62, d=td, w=tw), at=(xa, 0, td / 2), name="axle", parent=wa)
    m = b.buf()
    m.box((0.45, 0.5, 0.18), at=(-0.18, 0, 0.80), mat="metal")
    m.box((0.6, 1.2, 0.75), at=(-0.62, 0, 0.62), origin='b')
    m.box((2.5, 0.95, 0.45), at=(-1.65, 0, 0.95), origin='b', mat="dark")
    m.box((1.25, 2.1, 0.10), at=(-0.80, 0, 1.40), origin='b')                                                # platform
    for y in (1, -1):
        m.box((1.65, 0.62, 0.07), at=(xa + 0.02, y * 0.81, td + 0.08), origin='b')                          # fenders
        m.beam((xa - 0.80, y * 0.81, td + 0.10), (xa - 1.0, y * 0.81, 1.15), 0.62, 0.06, mat="body", up=(1, 0, 0))
        m.box((0.45, 0.30, 0.05), at=(-0.45, y * 0.95, 0.62), mat="metal")
        m.box((0.45, 0.30, 0.05), at=(-0.45, y * 0.95, 1.00), mat="metal")
        m.beam((-0.22, y * 1.05, 0.55), (-0.22, y * 1.05, 1.42), 0.05, mat="accent", up=(1, 0, 0))
    _hood(m, -3.0, -1.55, 0.60, 1.38, 2.10, slope=0.25)
    m.box((0.04, 0.95, 0.55), at=(-3.01, 0, 1.12), origin='b', mat="dark")
    for y in (1, -1):
        m.box((0.95, 0.03, 0.34), at=(-2.35, y * 0.61, 1.50), origin='b', mat="dark")
        m.box((0.05, 0.2, 0.14), at=(-3.02, y * 0.48, 1.76), mat="red")
    m.box((0.30, 1.5, 0.34), at=(-2.9, 0, 0.75), origin='b')
    m.tube((-1.75, -0.35, 2.05), (-1.75, -0.35, 2.75), 0.055, mat="metal", segs=6)
    m.cyl(0.09, 0.15, axis='Z', at=(-1.1, 0.45, 1.50 + 1.97), mat="beacon", segs=8)
    v.commit("rear", m, parent=wa)
    v.add(cab_operator(style='loader'), at=(-0.80, 0, 1.50), scale=(0.76, 0.92, 0.82), name="cab", parent=wa)
    _roof(v, (-0.80, 0, 1.50), (0.76, 0.92, 0.82), 'loader', parent=wa)
    v.point("smoke", (-1.75, -0.35, 2.8), parent=wa, rate=0.15)


@vehicle("Paver", show=[{}, dict(lift=8.0)])
def paver(b, lift=0.0):
    """Tracked asphalt paver: receiving hopper with a load of mix in front, engine hood, operator's platform with canopy, screed
    on tow arms behind.  6.6 x 3.0 (screed 4.2) x 3.6 m.
    Rig: lift (pitch of the screed arms: 0 paving, -8 raised for travel; the parameter counts up), smoke."""
    v = _Veh(b)
    for s in (1, -1):
        v.add(track_crawler(length=3.0, height=0.82, width=0.34), at=(-0.45, s * 0.98, 0), name="track_l" if s > 0 else "track_r")
    m = b.buf()
    m.box((3.6, 1.55, 0.7), at=(-0.4, 0, 0.42), origin='b', mat="dark")
    # hopper: two folding wings, sloping floor, mix
    for s in (1, -1):
        m.extrude([(s * 0.35, 0.62), (s * 1.42, 0.86), (s * 1.62, 1.50), (s * 1.56, 1.52), (s * 1.36, 0.93), (s * 0.35, 0.70)], 1.95, plane='YZ', at=(2.15, 0, 0))
        m.extrude([(s * 0.35, 0.62), (s * 1.42, 0.86), (s * 1.62, 1.50), (s * 0.35, 1.50)], 0.06, plane='YZ', at=(1.18, 0, 0))
        m.cyl(0.13, 0.9, axis='Y', at=(3.24, s * 0.55, 0.52), mat="metal", segs=10)                       # push rollers
        m.box((0.05, 0.05, 1.0), at=(3.05, s * 1.5, 0.9), mat="hivis")
    m.box((0.14, 2.3, 0.30), at=(3.10, 0, 0.55), mat="accent")
    m.box((2.0, 0.75, 0.06), at=(2.15, 0, 0.66), mat="metal")
    # body: deck, hood, platform, canopy
    m.box((2.55, 2.36, 0.62), at=(-0.15, 0, 0.98), origin='b')
    m.box((2.55, 0.03, 0.16), at=(-0.15, 1.19, 1.24), origin='b', mat="trim")
    m.box((2.55, 0.03, 0.16), at=(-0.15, -1.19, 1.24), origin='b', mat="trim")
    _hood(m, 0.05, 1.12, 1.05, 1.58, 2.02)
    m.box((0.75, 1.7, 0.04), at=(0.6, 0, 2.02), origin='b', mat="dark")
    m.tube((0.35, 0.85, 1.95), (0.35, 0.85, 2.55), 0.06, mat="metal", segs=6)
    m.box((1.35, 2.5, 0.07), at=(-0.75, 0, 1.60), origin='b', mat="metal")
    for s in (1, -1):
        m.box((0.42, 0.45, 0.42), at=(-0.85, s * 0.92, 1.67), origin='b', mat="trim")                       # seats
        m.box((0.10, 0.45, 0.50), at=(-1.08, s * 0.92, 2.05), origin='b', mat="trim")
        for x in (-0.12, -1.42):
            m.beam((x, s * 1.12, 1.65), (x, s * 1.02, 3.42), 0.07, mat="body", up=(1, 0, 0))
        m.handrail([(-1.42, s * 1.22, 1.67), (-0.12, s * 1.22, 1.67)], h=0.95, post_every=1.3)
    m.box((0.22, 1.7, 0.75), at=(-0.18, 0, 1.67), origin='b', mat="dark")                                    # console
    m.extrude([(0.25, 3.40), (0.25, 3.46), (-0.75, 3.62), (-1.80, 3.46), (-1.80, 3.40), (-0.75, 3.55)], 2.5, plane='XZ', mat="white")
    m.cyl(0.09, 0.15, axis='Z', at=(-0.75, 0.9, 3.66), mat="beacon", segs=8)
    # auger behind the tractor
    m.tube((-2.15, -1.9, 0.36), (-2.15, 1.9, 0.36), 0.06, mat="metal", segs=6)
    for i in range(13):
        m.cyl(0.19, 0.03, axis='Y', at=(-2.15, -1.8 + 0.3 * i, 0.36), rot=(0, 0, 14), mat="metal", segs=10)
    v.commit("body", m)
    l = b.buf()
    n = 9
    verts = [(1.22 + 1.80 * i / 3, -1.38 + 2.76 * k / n, 1.12 + 0.52 * sin(pi * k / n) * (1, 1.05, 0.9, 0.55)[i] + 0.05 * ((i * 5 + k * 3) % 3))
             for i in range(4) for k in range(n + 1)]
    f = [(i * (n + 1) + k, (i + 1) * (n + 1) + k, (i + 1) * (n + 1) + k + 1, i * (n + 1) + k + 1) for i in range(3) for k in range(n)]
    base = len(verts)
    verts += [(x, y, 0.86) for x in (1.22, 3.02) for y in (-1.3, 1.3)]
    f += [tuple([3 * (n + 1) + k for k in range(n + 1)] + [base + 3, base + 2])]
    l.raw(verts, f, mat="dark")
    b.rig(v.commit("mix", l), name="heap")
    # screed
    px, pz = 0.35, 0.95
    j = v.joint("lift", "pitch", at=(px, 0, pz), rot=(0, lift, 0), min=-8, max=0, rate=4)
    m = b.buf()
    for s in (1, -1):
        m.beam((0, s * 1.29, 0), (-2.75, s * 1.29, -0.38), 0.12, 0.24, mat="body")
        m.cyl(0.12, 0.2, axis='Y', at=(0, s * 1.29, 0), mat="metal", segs=8)
        m.box((0.9, 0.06, 0.62), at=(-2.95, s * 2.10, -0.95), origin='b')                                # end plates
        m.tube((-3.0, s * 1.6, -0.35), (-3.0, s * 1.6, 0.45), 0.03, mat="accent", segs=4)
        m.box((0.10, 0.3, 0.2), at=(-3.1, s * 1.6, 0.5), mat="dark")
    m.box((0.65, 4.2, 0.36), at=(-2.95, 0, -0.93), origin='b', mat="metal")
    m.box((0.55, 4.1, 0.22), at=(-2.90, 0, -0.57), origin='b')
    m.box((0.42, 4.2, 0.05), at=(-3.45, 0, -0.72), mat="metal")
    m.handrail([(-3.3, -2.0, -0.57), (-3.3, 2.0, -0.57)], h=0.75, post_every=1.0)
    for y in (-1.0, 1.0):
        m.box((0.05, 0.2, 0.12), at=(-3.29, y, -0.46), mat="red")
    v.commit("screed", m, parent=j)
    v.point("smoke", (0.35, 0.85, 2.6), rate=0.15)
    v.light("work", "wall", (-1.8, 0, 3.35), yaw=180, pitch=-55)
    v.finish()


# ==============================================================================================
# small excavator, backhoe loader, telehandler
# ==============================================================================================
@vehicle("Excavator.Mini", show=[{}, dict(slew=40.0, boom_angle=55.0, stick_angle=-125.0, bucket_angle=-100.0)])
def excavator_mini(b, boom_angle=28.0, stick_angle=-104.0, bucket_angle=-62.0, slew=0.0, blade=0.0):
    """5 t mini excavator: rubber-tracked undercarriage with a levelling blade, round-tailed upper with cab, A.Arm.Backhoe.
    ORIGIN: ground, slew axis.  Width 1.75, cab roof 2.55 m.
    Rig: elbow solver as V.Excavator.Tracked (turret, boom, stick, bucket, teeth), lift (pitch of the blade, -4 on the ground .. 22), smoke."""
    uc = undercarriage_crawler(length=2.35, height=0.56, width=0.36, gauge=1.38, slew_d=0.95)
    b.add(uc, name="undercarriage")
    zs = sock(uc, "slew").z
    v = _Veh(b)
    j = v.joint("lift", "pitch", at=(0.55, 0, 0.36), rot=(0, -blade, 0), min=-4, max=22, rate=20)
    m = b.buf()
    for s in (1, -1):
        m.beam((0, s * 0.34, 0), (1.02, s * 0.34, -0.10), 0.10, 0.12, mat="body")
    m.extrude([(1.02, -0.33), (1.10, -0.33), (1.06, -0.10), (1.10, 0.12), (1.04, 0.12), (0.98, -0.10)], 1.74, plane='XZ', mat=["worn"] * 3 + ["body"] * 5)
    m.box((0.04, 1.74, 0.07), at=(1.09, 0, -0.29), mat="worn")
    v.commit("blade", m, parent=j)
    tu = v.joint("turret", "yaw", at=(0, 0, zs), rot=(0, 0, slew), rate=60)
    m = b.buf()
    R, hw = 0.98, 0.84
    plan = [(0.80, -0.50), (0.80, 0.50), (0.62, hw), (-0.45, hw), (-0.78, 0.60), (-0.96, 0.25), (-0.96, -0.25), (-0.78, -0.60), (-0.45, -hw), (0.62, -hw)]
    m.extrude(plan, 0.14, plane='XY', center=False, mat="dark")
    # counterweight and hood wrap round the tail
    tail = [(-0.30, hw), (-0.45, hw), (-0.80, 0.60), (-0.98, 0.25), (-0.98, -0.25), (-0.80, -0.60), (-0.45, -hw), (-0.30, -hw)]
    m.extrude(tail, 0.46, plane='XY', center=False, at=(0, 0, 0.10), mat="trim")
    m.extrude([(x * 0.98, y * 0.98) for x, y in tail], 0.38, plane='XY', center=False, at=(0, 0, 0.56))
    m.box((1.0, 0.42, 0.62), at=(0.25, -0.60, 0.14), origin='b', taper=(0.95, 0.9))                       # side tank
    m.box((0.4, 0.3, 0.02), at=(0.3, -0.60, 0.77), mat="dark")
    m.tube((-0.55, -0.45, 0.9), (-0.55, -0.45, 1.12), 0.04, mat="metal", segs=6)
    # boom foot with its swing post
    bx, bz = 1.05, 0.42
    arm = arm_backhoe(boom=2.75, stick=1.5, bucket_w=0.6, boom_angle=boom_angle, stick_angle=stick_angle, bucket_angle=bucket_angle)
    rb = sock(arm, "ram_boom_base")
    for s in (1, -1):
        m.extrude([(0.70, 0.02), (1.15, -0.12), (bx + rb.x + 0.10, bz + rb.z - 0.10), (bx + rb.x + 0.08, bz + rb.z + 0.10), (bx + 0.12, bz + 0.12), (bx - 0.12, bz + 0.12),
                   (0.70, 0.22)], 0.06, plane='XZ', at=(0, s * 0.20, 0), mat="body")
    m.cyl(0.06, 0.52, axis='Y', at=(bx, 0, bz), mat="metal", segs=8)
    m.cyl(0.05, 0.60, axis='Y', at=(bx + rb.x, 0, bz + rb.z), mat="metal", segs=8)
    v.commit("upper", m, parent=tu)
    v.add(cab_operator(), at=(0.12, 0.22, 0.14), scale=(0.70, 0.80, 0.80), name="cab", parent=tu)
    _roof(v, (0.12, 0.22, 0.14), (0.70, 0.80, 0.80), 'excavator', parent=tu)
    v.add(arm, at=(bx, 0, bz), name="front", parent=tu)
    v.point("smoke", (-0.55, -0.45, 1.15), parent=tu, rate=0.1)
    b.solver("elbow", yaw="turret", links=["boom", "stick", "bucket"], tip="teeth")
    b.socket("slew", at=(0, 0, zs))


def _steer_axle(v, x, d, w, track, steer=0.0, parent=None):
    """Front axle of a tractor-like machine with earthmover tyres on steering knuckles."""
    b, wh = v.b, wheel_em(d=d, w=w)
    m = b.buf()
    yk = track / 2 - w / 2 - 0.06
    m.beam((x, -yk, d / 2), (x, yk, d / 2), 0.16, 0.18, mat="dark")
    m.cyl(0.17, 0.3, axis='Y', at=(x, 0, d / 2), mat="dark", segs=10)
    v.commit("axle_beam", m, parent=parent)
    for s, n in ((1, "l"), (-1, "r")):
        k = b.empty("knuckle_" + n, at=(x, s * yk, d / 2), rot=(0, 0, steer), parent=parent or v.root)
        b.add(wh, at=(0, s * (track / 2 - yk), 0), rot=(0, 0, 0 if s > 0 else 180), name="wheel_" + n, parent=k)


def _bucket(m, w, r=0.46, mat="body"):
    """Loader bucket about its pin: floor level at z=-0.33, opening to +X."""
    prof = [(0.98 * r / 0.46 * 0.95, -0.33), (0.05, -0.33), (-0.10, -0.18), (-0.10, 0.18), (0.12, 0.42), (0.20, 0.38), (-0.02, 0.14), (-0.02, -0.16), (0.09, -0.26),
            (0.98 * r / 0.46 * 0.95, -0.29)]
    m.extrude(prof, w, plane='XZ', mat=["worn"] * 2 + [mat] * 3 + ["worn"] * 7)                            # painted behind only
    side = [(0.88, -0.33), (0.05, -0.33), (-0.10, -0.18), (-0.10, 0.18), (0.12, 0.42), (0.20, 0.38), (0.62, -0.10)]
    for s in (1, -1):
        m.extrude(side, 0.05, plane='XZ', at=(0, s * (w / 2 - 0.01), 0), mat=[mat] * 5 + ["worn"] * 2 + (["worn", mat] if s > 0 else [mat, "worn"]))
    m.box((0.16, w, 0.05), at=(0.92, 0, -0.32), mat="worn")
    for i in range(7):
        m.box((0.16, 0.08, 0.05), at=(1.04, (i - 3) * (w - 0.12) / 6, -0.31), mat="worn")


@vehicle("Loader.Backhoe", show=[{}, dict(lift=50.0, tilt=-40.0, boom_angle=25.0, stick_angle=-80.0, bucket_angle=-60.0, swing=35.0)])
def loader_backhoe(b, lift=8.0, tilt=14.0, boom_angle=62.0, stick_angle=-146.0, bucket_angle=-130.0, swing=0.0, steer=0.0):
    """Backhoe loader: loading shovel in front, cab, big rear tyres, excavator arm folded behind.  About 6.7 x 2.35 x 3.0 m.
    Rig: lift (pitch of the arms from bucket-on-the-ground, 0..70), tilt (pitch of the bucket relative to the arms, 0 floor level at
    lift 0, + racked back; -78..40; level at any height = -lift), turret (yaw of the rear arm about its post, +-75), boom, stick,
    bucket (as A.Arm.Backhoe; travel 62 / -146 / -130), tip (bucket edge), teeth (backhoe), smoke."""
    v = _Veh(b)
    xr, dr, wr, xf, df, wf = -1.05, 1.55, 0.48, 1.20, 0.98, 0.36
    v.add(axle_em(track=1.72, d=dr, w=wr), at=(xr, 0, dr / 2), name="axle_rear")
    _steer_axle(v, xf, df, wf, 1.66, steer)
    m = b.buf()
    m.box((3.7, 0.62, 0.40), at=(0.15, 0, 0.62), origin='b', mat="dark")
    ring = lambda x, z, hw: [(x, -hw, 0.92), (x, hw, 0.92), (x, hw, z - 0.14), (x, hw - 0.14, z), (x, -hw + 0.14, z), (x, -hw, z - 0.14)]
    m.loft([ring(-0.1, 1.72, 0.46), ring(1.55, 1.56, 0.43), ring(1.95, 1.46, 0.40)])                       # bonnet
    m.box((0.05, 0.62, 0.42), at=(1.96, 0, 0.98), origin='b', mat="dark")
    for s in (1, -1):
        m.box((0.7, 0.03, 0.30), at=(1.05, s * 0.445, 1.06), origin='b', mat="dark")
        m.box((0.06, 0.16, 0.13), at=(1.97, s * 0.22, 1.33), mat="lens")
        # rear fenders, steps
        m.box((1.25, 0.52, 0.07), at=(xr, s * 0.88, dr + 0.06), origin='b')
        m.beam((xr + 0.60, s * 0.88, dr + 0.09), (xr + 0.92, s * 0.88, 1.12), 0.52, 0.06, mat="body", up=(1, 0, 0))
        m.beam((xr - 0.60, s * 0.88, dr + 0.09), (xr - 0.85, s * 0.88, 1.25), 0.52, 0.06, mat="body", up=(1, 0, 0))
        m.box((0.35, 0.24, 0.05), at=(0.05, s * 0.78, 0.55), mat="metal")
        m.box((0.55, 0.34, 0.42), at=(0.18, s * 0.60, 0.62), origin='b', mat="metal")
        # loader tower
        m.extrude([(-0.02, 0.95), (0.62, 0.70), (0.72, 0.70), (0.50, 1.72), (0.18, 1.72)], 0.10, plane='XZ', at=(0, s * 0.56, 0))
    m.tube((0.85, 0.30, 1.6), (0.85, 0.30, 2.25), 0.05, mat="metal", segs=6)
    m.box((1.5, 1.3, 0.10), at=(-0.78, 0, 1.10), origin='b')
    v.commit("body", m)
    v.add(cab_operator(style='loader'), at=(-0.80, 0, 1.18), scale=(0.86, 0.90, 0.80), name="cab")
    _roof(v, (-0.80, 0, 1.18), (0.86, 0.90, 0.80), 'loader')
    m = b.buf()
    m.cyl(0.08, 0.14, axis='Z', at=(-0.9, 0.35, 1.18 + 1.94), mat="beacon", segs=8)
    v.commit("beacon", m)
    # loader
    px, pz = 0.34, 1.58
    bx, bz = 2.40, 0.36
    li = v.joint("lift", "pitch", at=(px, 0, pz), rot=(0, -lift, 0), min=0, max=70, rate=30)
    ax, az = bx - px, bz - pz
    m = b.buf()
    for s in (1, -1):
        y = s * 0.70
        m.beam((0, y, 0), (1.25, y, -0.42), 0.10, 0.22, mat="body")
        end = Vector((1.18, y, -0.36)).lerp(Vector((ax, y, az)), 0.84)
        m.beam((1.18, y, -0.36), end, 0.10, 0.20, mat="body")
        m.beam(end, (ax, y, az), 0.10, 0.20, mat="worn")                        # comes through the back of the bucket
        m.cyl(0.10, 0.30, axis='Y', at=(0, s * 0.62, 0), mat="metal", segs=8)
        m.cyl(0.09, 0.16, axis='Y', at=(ax, y, az), mat="metal", segs=8)
        m.box((0.16, 0.12, 0.30), at=(1.08, y, -0.20), mat="body")
    m.tube((1.35, -0.7, -0.52), (1.35, 0.7, -0.52), 0.07, mat="body", segs=8)
    v.commit("loader_arms", m, parent=li)
    v.ram("ram_lift", (px, pz), (0.62, 0.86), (1.12, -0.44), lift, (0, 70), 0.06, None, li, ys=(-0.60, 0.60))
    ti = v.joint("tilt", "pitch", at=(ax, 0, az), rot=(0, -tilt, 0), parent=li, min=-78, max=40, rate=60)
    m = b.buf()
    _bucket(m, 2.32)
    for s in (1, -1):
        m.box((0.14, 0.05, 0.55), at=(-0.11, s * 0.50, 0.10), mat="metal")
        m.box((0.15, 0.20, 0.24), at=(0.045, s * 0.70, 0), mat="worn")          # pockets for the ends of the arms
    v.commit("shovel", m, parent=ti)
    v.point("tip", (1.0, 0, -0.33), parent=ti)
    q = lambda p: tuple(Vector((px, pz)) + Vector(_rot(p, lift)))
    base, lug = (ax - 1.02, az + 0.92), (-0.12, 0.36)
    L = [hypot(ax + _rot(lug, a)[0] - base[0], az + _rot(lug, a)[1] - base[1]) for a in range(-78, 41, 6)]
    e = _rot(lug, tilt)
    _cylinder(b, "ram_tilt", q(base), q((ax + e[0], az + e[1])), 0.05, L, li, ti, ys=(-0.50, 0.50))
    m = b.buf()
    for s in (1, -1):
        m.beam((base[0], s * 0.62, base[1]), (base[0] + 0.02, s * 0.62, base[1] - 0.45), 0.26, 0.12, mat="body", up=(1, 0, 0))
    v.commit("tilt_lugs", m, parent=li)
    # rear arm on its post, facing backwards
    xp, zp = -2.12, 0.98
    m = b.buf()
    m.box((0.35, 1.9, 0.42), at=(-1.78, 0, 0.62), origin='b')
    for s in (1, -1):                                    # stabiliser legs, folded up
        m.beam((-1.92, s * 0.92, 0.80), (-1.98, s * 1.05, 1.62), 0.16, 0.13, mat="body", up=(1, 0, 0))
        m.box((0.36, 0.10, 0.34), at=(-1.98, s * 1.08, 1.72), mat="metal")
    tail_lamps(m, -1.97, 0.60, 0.78, 0.68, 0.94)
    m.box((0.30, 0.42, 0.62), at=(-1.98, 0, 0.55), origin='b', mat="dark")
    v.commit("rear_frame", m)
    aft = b.rig(b.empty("aft", at=(xp, 0, zp), rot=(0, 0, 180), parent=v.root), name="aft")
    tu = v.joint("turret", "yaw", rot=(0, 0, swing), parent=aft, min=-75, max=75, rate=45)
    arm = arm_backhoe(boom=2.75, stick=1.75, bucket_w=0.6, boom_angle=boom_angle, stick_angle=stick_angle, bucket_angle=bucket_angle)
    rb = sock(arm, "ram_boom_base")
    m = b.buf()
    hx, hz = 0.22, 0.22
    for s in (1, -1):
        m.extrude([(-0.12, -0.35), (0.20, -0.38), (hx + rb.x + 0.10, hz + rb.z - 0.10), (hx + rb.x + 0.08, hz + rb.z + 0.10), (hx + 0.12, hz + 0.12), (hx - 0.12, hz + 0.12), (-0.12, 0.10)],
                  0.06, plane='XZ', at=(0, s * 0.20, 0))
    m.cyl(0.10, 0.75, axis='Z', at=(0, 0, -0.05), mat="metal", segs=8)
    m.cyl(0.06, 0.52, axis='Y', at=(hx, 0, hz), mat="metal", segs=8)
    v.commit("post", m, parent=tu)
    v.add(arm, at=(hx, 0, hz), name="backhoe", parent=tu)
    v.point("smoke", (0.85, 0.30, 2.3), rate=0.12)
    v.finish(x0=-2.8, x1=3.45)


@vehicle("Telehandler", show=[{}, dict(boom=50.0, extend=2.2, tilt=-50.0)])
def telehandler(b, boom=-9.0, extend=0.0, tilt=9.0, load=True, steer=0.0):
    """Telescopic handler: four big tyres, cab low on the left, boom pivoted at the rear, pallet forks.  About 6.4 x 2.35 x 2.6 m, lift 11 m.
    Rig: boom (pitch -9..62), extend, extend2 (forward, 0..2.6 each, move them together), tilt (pitch of the forks relative to the
    boom, level = -boom; -75..30), cargo (pallet of blocks), tip."""
    v = _Veh(b)
    d, w, tr = 1.25, 0.42, 1.90
    xf, xr = 1.42, -1.45
    v.add(axle_em(track=tr, d=d, w=w), at=(xr, 0, d / 2), name="axle_rear")
    _steer_axle(v, xf, d, w, tr, steer)
    m = b.buf()
    m.box((4.3, 0.95, 0.42), at=(-0.1, 0, 0.52), origin='b', mat="dark")
    m.box((4.35, 0.9, 0.24), at=(-0.1, 0, 0.90), origin='b')
    # rear towers for the boom pivot, engine pod on the right, fenders
    px, pz, by = -2.05, 1.86, -0.02
    for s in (1, -1):
        m.extrude([(-2.35, 0.75), (-1.35, 0.75), (-1.75, pz + 0.18), (-2.28, pz + 0.18)], 0.09, plane='XZ', at=(0, by + s * 0.34, 0))
        for x in (xf, xr):
            m.box((1.15, 0.46, 0.06), at=(x, s * tr / 2, d + 0.06), origin='b', mat="dark")
            m.beam((x + (0.56 if x > 0 else -0.56), s * tr / 2, d + 0.09), (x + (0.72 if x > 0 else -0.72), s * tr / 2, d - 0.25), 0.46, 0.05, mat="dark", up=(1, 0, 0))
            m.beam((x, s * 0.4, 1.0), (x, s * 0.75, d + 0.06), 0.10, mat="body", up=(1, 0, 0))
    m.box((0.35, 1.9, 0.40), at=(-2.35, 0, 0.62), origin='b')
    tail_lamps(m, -2.53, 0.66, 0.86, 0.68, 0.96)
    ring = lambda x, z: [(x, -1.12, 0.62), (x, -0.45, 0.62), (x, -0.45, z), (x, -1.0, z), (x, -1.12, z - 0.14)]
    m.loft([ring(-0.72, 1.42), ring(0.68, 1.28)])
    m.box((1.0, 0.03, 0.36), at=(0.0, -1.125, 0.80), origin='b', mat="dark")
    m.tube((-0.55, -0.70, 1.40), (-0.55, -0.70, 1.95), 0.05, mat="metal", segs=6)
    m.box((1.45, 0.75, 0.10), at=(-0.03, 0.78, 0.62), origin='b', mat="metal")
    m.box((0.12, 0.6, 0.14), at=(2.08, 0, 0.95), mat="metal")
    for s in (1, -1):
        m.box((0.06, 0.2, 0.14), at=(2.10, s * 0.75, d + 0.0), mat="lens")
        m.beam((2.0, s * 0.40, 1.0), (2.08, s * 0.75, d), 0.06, mat="body")
    v.commit("body", m)
    v.add(cab_operator(style='loader'), at=(-0.03, 0.80, 0.72), scale=(0.78, 0.50, 0.80), name="cab")
    _roof(v, (-0.03, 0.80, 0.72), (0.78, 0.50, 0.80), 'loader')
    m = b.buf()
    m.cyl(0.08, 0.14, axis='Z', at=(-0.2, 0.8, 0.72 + 1.94), mat="beacon", segs=8)
    v.commit("beacon", m)
    bo = v.joint("boom", "pitch", at=(px, by, pz), rot=(0, -boom, 0), min=-9, max=62, rate=15)
    L = 3.75
    m = b.buf()
    m.box((L + 0.35, 0.44, 0.52), at=(L / 2 - 0.12, 0, 0.0))
    m.box((0.14, 0.50, 0.58), at=(L, 0, 0), mat="metal")
    m.cyl(0.12, 0.80, axis='Y', mat="metal", segs=10)
    for s in (1, -1):
        m.box((2.2, 0.02, 0.18), at=(L / 2 + 0.2, s * 0.225, 0.02), mat="trim")
        m.box((0.3, 0.06, 0.2), at=(1.72, s * 0.17, -0.30), mat="metal")
    v.commit("boom", m, parent=bo)
    v.ram("ram_boom", (px, pz), (px + 0.72, 0.98), (1.72, -0.34), boom, (-9, 62), 0.085, None, bo, ys=(0.0,))
    e1 = v.joint("extend", "forward", at=(extend, 0, 0), parent=bo, min=0, max=2.6, rate=0.9)
    m = b.buf()
    m.box((L, 0.35, 0.42), at=(L / 2 + 0.12, 0, 0), mat="white")
    m.box((0.10, 0.39, 0.46), at=(L + 0.10, 0, 0), mat="metal")
    v.commit("boom_2", m, parent=e1)
    e2 = v.joint("extend2", "forward", at=(extend, 0, 0), parent=e1, min=0, max=2.6, rate=0.9)
    m = b.buf()                                          # last section with the drop head
    m.box((L, 0.26, 0.32), at=(L / 2 + 0.25, 0, 0), mat="white")
    head = (L + 0.72, -0.78)
    m.extrude([(L - 0.05, 0.18), (L + 0.38, 0.18), (head[0] + 0.12, head[1] + 0.05), (head[0], head[1] - 0.12), (head[0] - 0.18, head[1] - 0.02), (L + 0.05, -0.18)], 0.28, plane='XZ')
    m.cyl(0.09, 0.62, axis='Y', at=(head[0], 0, head[1]), mat="metal", segs=8)
    v.commit("boom_3", m, parent=e2)
    ti = v.joint("tilt", "pitch", at=(head[0], 0, head[1]), rot=(0, -tilt, 0), parent=e2, min=-75, max=30, rate=40)
    m = b.buf()
    gz = -(pz + _rot(head, -9)[1]) + 0.10                # fork height in the carriage when the boom is down
    m.box((0.10, 0.16, 0.42), at=(0.06, 0, 0.05), mat="dark")
    for z in (0.30, gz + 0.12):
        m.box((0.10, 1.25, 0.12), at=(0.16, 0, z), mat="dark")
    for s in (1, -1):
        m.box((0.08, 0.10, 0.30 - gz), at=(0.16, s * 0.55, gz + 0.12), origin='b', mat="dark")
        m.box((0.06, 0.14, 0.60), at=(0.25, s * 0.38, gz - 0.02), origin='b', mat="metal")
        m.box((1.20, 0.14, 0.05), at=(0.84, s * 0.38, gz), mat="metal")
        m.tube((0.16, s * 0.55, 0.30), (0.16, s * 0.55, 0.95), 0.03, mat="dark", segs=5)
    m.tube((0.16, -0.55, 0.95), (0.16, 0.55, 0.95), 0.03, mat="dark", segs=5)
    v.commit("forks", m, parent=ti)
    v.point("tip", (1.4, 0, gz), parent=ti)
    if load:
        m = b.buf()
        x = 0.92
        for y in (-0.5, 0, 0.5):
            m.box((1.15, 0.12, 0.10), at=(x, y, gz + 0.03), origin='b', mat="timber")
        m.box((1.2, 1.15, 0.04), at=(x, 0, gz + 0.13), origin='b', mat="timber")
        for k in range(3):
            for i in range(2):
                m.box((0.56, 1.06, 0.23), at=(x - 0.29 + 0.58 * i, 0, gz + 0.17 + 0.25 * k), origin='b', mat="concrete" if (k + i) % 2 else "brick")
        b.rig(v.commit("pallet", m, parent=ti), name="cargo")
    v.point("smoke", (-0.55, -0.70, 2.0), rate=0.12)
    v.finish(x0=-2.53, x1=2.15)


# ==============================================================================================
# piling / drill rig
# ==============================================================================================
@vehicle("Drill.Piling", show=[{}, dict(slew=30.0, drill=0.5)])
def drill_piling(b, slew=0.0, drill=6.2, mast=0.0, height=18.0):
    """Rotary piling rig on tracks: 18 m lattice-free mast in front, kelly bar with a drilling auger, rope to the swivel, two back-stay rams.
    ORIGIN: ground, slew axis.
    Rig: slew (yaw), mast (pitch about its foot, 0 plumb .. 12 leaned back), drill (up: height of the rotary head above the mast foot,
    0.62..10.1; the auger is clear of the ground above 4.6), auger (yaw of kelly and auger, no limits), tip, smoke, dust."""
    v = _Veh(b)
    uc = undercarriage_crawler(length=5.0, height=0.98, width=0.70, gauge=2.90, slew_d=1.7)
    v.add(uc, name="undercarriage")
    zs = sock(uc, "slew").z
    sl = v.joint("slew", "yaw", at=(0, 0, zs), rate=25)
    hw = 1.45
    m = b.buf()
    plan = [(1.7, -0.9), (1.7, hw), (-3.0, hw), (-3.35, hw - 0.4), (-3.35, -hw + 0.4), (-3.0, -hw), (0.6, -hw), (0.6, -0.9)]
    m.extrude(plan, 0.30, plane='XY', center=False, mat="dark")
    _hood(m, -2.45, 0.15, hw - 0.04, 0.30, 1.85)
    m.box((0.95, 2 * hw - 0.02, 1.35), at=(-2.92, 0, 0.18), origin='b', mat="trim", taper=(0.8, 0.96))
    for s in (1, -1):
        for i in range(2):
            m.box((1.05, 0.03, 0.95), at=(-1.75 + 1.2 * i, s * (hw - 0.03), 0.55), origin='b', mat="dark" if i == 0 else "white")
        m.handrail([(-2.3, s * (hw - 0.12), 1.85), (0.0, s * (hw - 0.12), 1.85)], h=0.95, post_every=1.2)
    m.tube((-1.9, 0.7, 1.8), (-1.9, 0.7, 2.55), 0.08, mat="metal", segs=8)
    m.cyl(0.42, 0.9, axis='Y', at=(-0.55, -0.1, 2.15), mat="metal", segs=12)                             # main winch
    for s in (1, -1):
        m.cyl(0.52, 0.05, axis='Y', at=(-0.55, -0.1 + s * 0.46, 2.15), mat="dark", segs=12)
        # mast cradle: cheeks to the foot pin
        m.extrude([(0.3, 0.0), (1.75, 0.0), (2.55, -0.40), (2.62, 0.10), (2.0, 0.62), (0.3, 0.62)], 0.12, plane='XZ', at=(0, s * 0.42 - 0.05, 0))
    v.commit("upper", m, parent=sl)
    v.add(cab_operator(), at=(0.72, 0.93, 0.32), scale=(0.95, 0.78, 0.95), name="cab", parent=sl)
    _roof(v, (0.72, 0.93, 0.32), (0.95, 0.78, 0.95), 'excavator', parent=sl)
    # mast about its foot pin
    fx, fz = 2.42, -0.12
    y0 = -0.05
    ma = v.joint("mast", "pitch", at=(fx, y0, fz), rot=(0, -mast, 0), parent=sl, min=0, max=12, rate=4)
    H = height - zs - fz
    zb = -0.45
    m = b.buf()
    m.cyl(0.10, 1.1, axis='Y', mat="metal", segs=8)
    m.box((0.62, 0.62, H + 0.1), at=(0.12, 0, zb), origin='b')
    for s in (1, -1):
        m.box((0.10, 0.10, H - 0.6), at=(0.48, s * 0.26, zb + 0.1), origin='b', mat="metal")             # guide rails
        m.box((0.02, 0.10, H - 1.0), at=(0.12, s * 0.32, zb + 0.6), origin='b', mat="trim")
    k = int(H / 2.4)
    for i in range(1, k):
        m.box((0.70, 0.70, 0.10), at=(0.12, 0, zb + H * i / k), mat="body")
    zt = zb + H + 0.1
    m.extrude([(-0.55, zt - 0.1), (0.42, zt - 0.1), (1.28, zt + 0.18), (1.28, zt + 0.42), (-0.55, zt + 0.42)], 0.34, plane='XZ')
    for x in (1.05, -0.42):
        m.cyl(0.32, 0.12, axis='Y', at=(x, 0, zt + 0.42), mat="dark", segs=12)
    m.box((0.16, 0.16, 0.2), at=(0.3, 0, zt + 0.42), origin='b', mat="beacon")
    m.box((0.45, 0.9, 0.22), at=(0.25, 0, zb - 0.12), mat="dark")
    for s in (1, -1):
        m.box((0.24, 0.14, 0.30), at=(-0.22, s * 0.40, 5.2), mat="metal")
        m.box((0.18, 0.22, 0.16), at=(0.2, s * 0.45, 9.0), mat="lens")
    m.tube((-0.55, 0, zt + 0.4), (-2.75, 0, 2.35), 0.03, mat="dark", segs=4)
    v.commit("mast", m, parent=ma)
    v.light("mast", "flood", (0.5, 0, 9.0), parent=ma, pitch=-78)
    v.ram("ram_mast", (fx, zs + fz), (0.35, zs + 1.75), (-0.24, 5.2), mast, (0, 12), 0.13, sl, ma, ys=(y0 - 0.40, y0 + 0.40))
    # rotary head, kelly, auger
    kx, z_low = 1.05, 0.62
    dj = v.joint("drill", "up", at=(kx, 0, z_low + drill), parent=ma, min=z_low, max=z_low + 9.5, rate=1.2)
    m = b.buf()
    m.box((0.50, 0.95, 0.75), at=(-0.36, 0, 0.0), origin='b', mat="trim")
    m.cyl(0.36, 0.70, axis='Z', at=(0, 0, 0.35), mat="metal", segs=14)
    for s in (1, -1):
        m.cyl(0.15, 0.42, axis='Z', at=(-0.12, s * 0.42, 0.95), mat="dark", segs=8)
    m.box((0.3, 0.4, 0.4), at=(0, 0, 0.9), mat="metal")
    v.commit("rotary_head", m, parent=dj)
    au = v.joint("auger", "yaw", at=(0, 0, 0), parent=dj, rate=120)
    m = b.buf()
    la = 5.4                                             # kelly below the head, auger at its end
    m.cyl(0.19, 6.6, axis='Z', at=(0, 0, 1.0), mat="metal", segs=8, smooth=False)
    for z in (-1.2, 0.0, 1.2, 2.4, 3.6):
        m.cyl(0.225, 0.08, axis='Z', at=(0, 0, z), mat="accent", segs=8, smooth=False)
    zt_, n, r, pitch = -2.3, 40, 0.55, 0.62
    m.cyl(0.10, 3.0, axis='Z', at=(0, 0, zt_ - 1.5), mat="metal", segs=8)
    P = [(cos(2 * pi * i / 10), sin(2 * pi * i / 10), zt_ - 0.35 - pitch * i / 10) for i in range(n + 1)]
    for a, c in zip(P[:-1], P[1:]):
        m.loft([[(a[0] * q, a[1] * q, a[2] + e) for q, e in ((0.08, 0), (r, 0), (r, 0.05), (0.08, 0.05))],
                [(c[0] * q, c[1] * q, c[2] + e) for q, e in ((0.08, 0), (r, 0), (r, 0.05), (0.08, 0.05))]], mat="worn")
    m.cyl(0.12, 0.3, axis='Z', at=(0, 0, zt_ - 3.1), mat="worn", segs=6, r2=0.10)
    v.commit("kelly", m, parent=au)
    v.point("tip", (0, 0, zt_ - 3.2), parent=dj)
    # rope from the mast head to the swivel on the kelly
    v.point("swivel", (0, 0, 4.3), parent=dj)
    buf = b.buf()
    buf.tube((0, 0, 0), (1, 0, 0), 0.035, mat="dark", segs=5)
    M = local_matrix(ma)
    b.aimed("rope", buf, M @ Vector((kx + 0.03, 0, zt + 0.12)), M @ Vector((kx, 0, z_low + drill + 4.3)), "swivel", parent=ma, stretch=True)
    v.point("smoke", (-1.9, 0.7, 2.6), parent=sl, rate=0.2)
    v.point("dust", (fx + kx, 0, -zs + 0.1), parent=sl)
    sl.matrix_basis = xform((0, 0, zs), (0, 0, slew))
    b.socket("slew", at=(0, 0, zs))


# ==============================================================================================
# farm tractor
# ==============================================================================================
@vehicle("Tractor.Farm", show=[{}, dict(trailer=False), dict(tilt=40.0, load=False)])
def tractor_farm(b, trailer=True, load=True, tilt=0.0, articulation=0.0, steer=0.0):
    """Farm tractor, alone or with a tandem-axle tipping trailer of grain.  Tractor 4.4 x 2.3 x 2.9 m, with trailer 10.6 m.
    Rig: hitch (yaw of the trailer), tilt (pitch of the trailer body, 0..48), smoke, heap."""
    v = _Veh(b)
    dr, wr, xr, df, wf, xf = 1.80, 0.52, -0.95, 1.30, 0.42, 1.65
    v.add(axle_em(track=1.74, d=dr, w=wr), at=(xr, 0, dr / 2), name="axle_rear")
    _steer_axle(v, xf, df, wf, 1.72, steer)
    m = b.buf()
    m.box((2.9, 0.46, 0.46), at=(0.45, 0, 0.66), origin='b', mat="dark")
    ring = lambda x, z, h: [(x, -h, 0.98), (x, h, 0.98), (x, h, z - 0.20), (x, h - 0.16, z), (x, -h + 0.16, z), (x, -h, z - 0.20)]
    m.loft([ring(0.15, 1.92, 0.42), ring(1.75, 1.74, 0.38), ring(2.18, 1.56, 0.32)])
    m.box((0.04, 0.46, 0.44), at=(2.18, 0, 1.02), origin='b', mat="dark")
    for s in (1, -1):
        m.box((1.1, 0.03, 0.34), at=(1.15, s * 0.405, 1.10), origin='b', mat="dark")
        m.box((0.05, 0.13, 0.12), at=(2.20, s * 0.22, 1.40), mat="lens")
        # fenders wrap the rear wheels
        fz = dr / 2
        for a0, a1 in ((150, 118), (118, 85), (85, 52), (52, 22)):
            p, q = [(xr + 1.02 * cos(radians(a)), s * 0.90, fz + 1.02 * sin(radians(a))) for a in (a0, a1)]
            m.beam(p, q, 0.54, 0.05, mat="body", up=(0, 0, 1))
        m.box((0.05, 0.24, 0.12), at=(xr - 0.89, s * 0.90, fz + 0.50), mat="red")
        m.box((0.42, 0.26, 0.04), at=(0.02, s * 0.70, 0.62), mat="metal")
        m.box((0.42, 0.26, 0.04), at=(0.02, s * 0.70, 0.92), mat="metal")
        m.box((0.55, 0.26, 0.34), at=(0.36, s * 0.42, 0.70), origin='b', mat="dark")
        m.beam((xf, s * 0.35, 0.8), (xf, s * 0.62, df + 0.10), 0.05, mat="dark", up=(1, 0, 0))
        m.box((0.80, 0.40, 0.04), at=(xf - 0.08, s * 0.86, df + 0.08), mat="body")
    m.box((0.40, 0.75, 0.42), at=(2.42, 0, 0.62), origin='b', mat="metal")                                  # front weights
    m.tube((0.42, -0.44, 1.5), (0.42, -0.44, 2.70), 0.05, mat="metal", segs=6)
    m.tube((0.42, -0.44, 1.75), (0.42, -0.44, 2.25), 0.085, mat="dark", segs=8)
    m.box((1.35, 1.1, 0.14), at=(-0.72, 0, 1.02), origin='b', mat="dark")
    m.box((0.35, 0.16, 0.12), at=(xr - 0.85, 0, 0.62), mat="metal")
    v.commit("body", m)
    v.add(cab_operator(style='loader'), at=(-0.70, 0, 1.12), scale=(0.80, 0.82, 0.78), name="cab")
    _roof(v, (-0.70, 0, 1.12), (0.80, 0.82, 0.78), 'loader')
    m = b.buf()
    m.cyl(0.08, 0.14, axis='Z', at=(-0.95, 0.4, 1.12 + 1.90), mat="beacon", segs=8)
    v.commit("beacon", m)
    v.point("smoke", (0.42, -0.44, 2.75), rate=0.15)
    x0 = xr - 1.05
    if trailer:
        hx = x0 + 0.05
        h = v.joint("hitch", "yaw", at=(hx, 0, 0.62), rot=(0, 0, articulation), min=-80, max=80)
        L, hw = 5.2, 1.14
        xb1 = -1.35 - L                                  # tail of the body in hitch space
        zb = 0.62                                        # body floor above the hitch
        m = b.buf()
        for s in (1, -1):
            m.beam((0, 0, 0), (-1.6, s * 0.42, 0.12), 0.10, 0.14, mat="dark")
            m.box((L - 0.2, 0.10, 0.20), at=(-1.45 - L / 2 + 0.1, s * 0.42, 0.05), origin='b', mat="dark")
        m.box((0.16, 0.14, 0.12), at=(0.02, 0, 0), mat="metal")
        m.box((0.10, 0.10, 0.62), at=(-0.85, 0.32, -0.40), origin='b', mat="metal")
        m.beam((-3.95, -0.5, 0.02), (-3.95, 0.5, 0.02), 0.14, 0.20, mat="dark")
        m.box((0.10, 2.1, 0.16), at=(xb1 + 0.05, 0, 0.18), mat="dark")
        tail_lamps(m, xb1 + 0.0, 0.80, 1.02, 0.11, 0.25)
        v.commit("trailer_frame", m, parent=h)
        dt, wt = 1.05, 0.42
        for i, x in enumerate((-3.45, -4.62)):
            v.add(axle_trailer(dual=False, d=dt, w=wt, track=1.72), at=(x, 0, dt / 2 - 0.62), name=f"trailer_axle_{i + 1}", parent=h)
        t = v.joint("tilt", "pitch", at=(xb1 + 0.25, 0, zb - 0.16), rot=(0, -tilt, 0), parent=h, min=0, max=48, rate=8)
        m = b.buf()
        z0 = 0.16
        m.box((L, 2 * hw, 0.08), at=(L / 2 - 0.25, 0, z0), origin='b', mat="metal")
        for s in (1, -1):
            m.box((L, 0.06, 1.25), at=(L / 2 - 0.25, s * (hw - 0.03), z0), origin='b', mat="trim")
            for i in range(6):
                m.box((0.09, 0.08, 1.25), at=(-0.2 + (L - 0.1) * i / 5, s * (hw + 0.02), z0), origin='b', mat="trim")
            m.box((L + 0.06, 0.12, 0.09), at=(L / 2 - 0.25, s * (hw - 0.01), z0 + 1.25), origin='b', mat="white")
            m.box((L - 0.4, 0.10, 0.16), at=(L / 2 - 0.1, s * 0.42, 0.0), origin='b', mat="dark")
        m.box((0.07, 2 * hw, 1.25), at=(-0.24, 0, z0), origin='b', mat="trim")
        m.box((0.07, 2 * hw, 1.45), at=(L - 0.26, 0, z0), origin='b', mat="trim")
        m.cyl(0.08, 1.2, axis='Y', mat="metal", segs=8)
        v.commit("tipping_body", m, parent=t)
        if load:
            b.rig(v.add(load_heap(length=round(L - 0.2, 2), width=round(2 * hw - 0.14, 2), height=0.45, skirt=0.5), at=(L / 2 - 0.25, 0, z0 + 1.0), parent=t,
                        name="grain"), name="heap")
        x0 = hx + xb1
    v.finish(x0=x0, x1=2.62)


# ==============================================================================================
# small craft
# ==============================================================================================
def _nav(b, x, y, z, m):
    """Side lights: red to port, green to starboard."""
    m.box((0.22, 0.10, 0.16), at=(x, y, z), mat="red")
    m.box((0.22, 0.10, 0.16), at=(x, -y, z), mat="leaf")


@vehicle("Boat.Fishing", show=[{}], tags=("marine",))
def boat_fishing(b, length=17.0, beam=5.8):
    """Inshore trawler: high bow with a bulwark, white wheelhouse forward, mast with derrick, net drum and a stern gantry with trawl
    doors.  17.5 x 5.9 m.  ORIGIN: underside of the hull at midships; draught 1.62 (socket `waterline`).
    Rig: fan (radar), derrick (yaw of the cargo boom, +-60), smoke, flag."""
    hull = hull_craft(kind='fishing', length=length, beam=beam)
    b.add(hull, name="hull")
    zd = sock(hull, "deck").z + 0.02
    hx = 0.16 * length                                   # wheelhouse
    m = b.buf()
    plan = [(-1.9, -1.55), (1.35, -1.55), (1.75, -1.0), (1.75, 1.0), (1.35, 1.55), (-1.9, 1.55)]
    m.extrude(plan, 2.35, plane='XY', center=False, at=(hx, 0, zd), mat="white")
    m.extrude([(x * 0.985, y * 0.99) for x, y in plan], 0.45, plane='XY', center=False, at=(hx, 0, zd), mat="body")
    up = [(-1.3, -1.35), (1.15, -1.35), (1.50, -0.85), (1.50, 0.85), (1.15, 1.35), (-1.3, 1.35)]
    z1 = zd + 2.35
    m.extrude([(x + (0.15 if x > 0 else -0.25), y * 1.12) for x, y in up], 0.08, plane='XY', center=False, at=(hx, 0, z1), mat="white")
    m.loft([[(hx + x, y, z1 + 0.05) for x, y in up], [(hx + x * (1.06 if x > 0 else 1), y * 1.02, z1 + 2.05) for x, y in up]], mat="white")
    m.extrude([(x + (0.35 if x > 0 else -0.15), y * 1.12) for x, y in up], 0.12, plane='XY', center=False, at=(hx, 0, z1 + 2.05), mat="body")
    for s in (1, -1):
        for x in (-0.75, 0.35):
            m.box((0.85, 0.05, 0.75), at=(hx + x, s * 1.37, z1 + 1.35), mat="glass")
        for x in (-0.9, 0.3):
            m.cyl(0.17, 0.05, axis='Y', at=(hx + x, s * 1.57, zd + 1.55), mat="glass", segs=8)
        m.box((0.05, 0.72, 0.75), at=(hx + 1.555, s * 0.41, z1 + 1.35), rot=(0, 2, 0), mat="glass")
        m.beam((hx + 1.21, s * 1.32, z1 + 1.37), (hx + 1.49, s * 0.93, z1 + 1.37), 0.05, 0.72, mat="glass")
        m.pipe([(hx - 1.35, s * 1.1, z1 + 2.17), (hx - 1.35, s * 1.1, z1 + 2.5), (hx + 1.2, s * 1.1, z1 + 2.5), (hx + 1.2, s * 1.1, z1 + 2.17)], 0.025, mat="metal", segs=4)
        m.cyl(0.30, 0.08, axis='Y', at=(hx - 0.35, s * 1.60, zd + 1.55), mat="hivis", segs=12)                 # life ring
        m.cyl(0.17, 0.09, axis='Y', at=(hx - 0.35, s * 1.60, zd + 1.55), mat="white", segs=10)
    m.box((0.05, 0.75, 1.75), at=(hx - 1.91, 0.6, zd + 0.1), origin='b', mat="timber")
    _nav(b, hx + 0.6, 1.62, z1 + 2.0, m)
    # mast and stays
    mx, mz = hx - 1.05, z1 + 6.0
    m.tube((mx, 0, z1 + 2.1), (mx, 0, mz), 0.09, r2=0.05, mat="white", segs=8)
    m.box((0.10, 1.7, 0.08), at=(mx, 0, z1 + 4.6), mat="white")
    m.box((0.16, 0.16, 0.2), at=(mx, 0, mz), origin='b', mat="lens")
    bow = (0.505 * length, 0, zd + 2.35)
    m.tube((mx, 0, mz - 0.1), bow, 0.02, mat="metal", segs=4)
    for s in (1, -1):
        m.tube((mx, s * 0.05, mz - 0.4), (hx - 2.8, s * 2.6, zd + 0.75), 0.02, mat="metal", segs=4)
        m.box((0.22, 0.28, 0.2), at=(mx - 0.1, s * 0.75, z1 + 4.45), mat="lens")
    # foredeck: windlass, anchor, bollards
    m.cyl(0.24, 0.9, axis='Y', at=(0.35 * length, 0, zd + 1.2), mat="metal", segs=10)
    m.box((0.7, 1.1, 0.55), at=(0.35 * length, 0, zd + 0.45), origin='b')
    # work deck: hatch, net drum, winch, fish boxes
    m.box((2.1, 1.9, 0.45), at=(-0.6, 0, zd), origin='b')
    m.box((2.2, 2.0, 0.08), at=(-0.6, 0, zd + 0.45), origin='b', mat="metal")
    nx = -0.36 * length
    m.cyl(0.62, 2.0, axis='Y', at=(nx, 0, zd + 0.95), mat="leaf2", segs=12)
    m.cyl(0.68, 0.9, axis='Y', at=(nx, 0.2, zd + 0.95), mat="hivis", segs=12)
    for s in (1, -1):
        m.cyl(0.85, 0.07, axis='Y', at=(nx, s * 1.05, zd + 0.95), segs=14, mat="metal")
        m.beam((nx - 0.35, s * 1.16, zd), (nx, s * 1.16, zd + 1.0), 0.10, mat="body", up=(1, 0, 0))
        m.beam((nx + 0.35, s * 1.16, zd), (nx, s * 1.16, zd + 1.0), 0.10, mat="body", up=(1, 0, 0))
    for i, (x, y, k) in enumerate(((-3.0, 1.6, 3), (-3.0, 0.9, 2), (-2.35, 1.6, 2), (-3.0, -1.7, 2), (-2.35, -1.7, 1))):
        for j in range(k):
            m.box((0.58, 0.62, 0.26), at=(x, y, zd + 0.28 * j), origin='b', mat=("trim", "white", "accent")[(i + j) % 3])
    # stern gantry with trawl doors
    gx, gz = -0.455 * length, zd + 3.6
    for s in (1, -1):
        m.beam((gx, s * 2.15, zd), (gx - 0.15, s * 1.75, gz), 0.18, mat="accent", up=(1, 0, 0))
        m.beam((gx + 1.1, s * 2.2, zd), (gx - 0.10, s * 1.80, gz - 0.7), 0.12, mat="accent", up=(1, 0, 0))
        m.cyl(0.18, 0.12, axis='X', at=(gx - 0.2, s * 1.2, gz - 0.35), mat="dark", segs=10)
        m.box((1.0, 0.10, 1.3), at=(gx - 0.05, s * 2.42, zd + 1.0), origin='b', mat="red")
        m.tube((gx - 0.1, s * 1.9, gz - 0.2), (gx - 0.05, s * 2.42, zd + 2.3), 0.02, mat="dark", segs=4)
    m.beam((gx - 0.15, -1.85, gz), (gx - 0.15, 1.85, gz), 0.20, mat="accent")
    # exhaust
    m.tube((hx - 1.7, -0.9, z1), (hx - 1.7, -0.9, z1 + 1.9), 0.13, mat="metal", segs=8)
    m.tube((hx - 1.7, -0.9, z1 + 0.3), (hx - 1.7, -0.9, z1 + 1.5), 0.19, mat="trim", segs=8)
    b.commit("outfit", m)
    j = b.joint("derrick", "yaw", at=(mx - 0.12, 0, z1 + 2.7), min=-60, max=60, rate=8)
    m = b.buf()
    m.tube((0, 0, 0), (-4.6, 0, 1.5), 0.075, r2=0.05, mat="white", segs=6)
    m.tube((-4.5, 0, 1.45), (-0.02, 0, 3.2), 0.02, mat="metal", segs=4)
    m.tube((-4.5, 0, 1.4), (-4.5, 0, -1.4), 0.02, mat="dark", segs=4)
    m.box((0.16, 0.12, 0.28), at=(-4.5, 0, -1.5), mat="accent")
    b.commit("boom", m, parent=j)
    _radar(b, (hx + 0.3, 0, z1 + 2.17), 0.42)
    _smoke(b, (hx - 1.7, -0.9, z1 + 2.0), rate=0.2)
    _flag(b, (-0.498 * length, 0, zd + 0.95), h=1.6)
    b.light("deck", "flood", at=(mx - 0.2, 0, z1 + 4.45), pitch=-50, yaw=180)
    for n in ("waterline", "deck"):
        b.socket(n, at=tuple(sock(hull, n)))


@vehicle("Boat.Yacht", show=[{}, dict(sails=False)], tags=("marine",))
def boat_yacht(b, length=12.5, beam=3.9, sails=True):
    """Sloop with mainsail and genoa set (sails=False: furled).  12.5 x 3.9 m, masthead 17.3 m above the origin.
    ORIGIN: underside of the canoe body at midships, the fin reaches 1.4 m below it; draught 0.69 (socket `waterline`).
    Rig: sail (yaw of boom and mainsail about the mast, -70..70; the genoa stays), flag."""
    L = length
    hull = hull_craft(kind='yacht', length=L, beam=beam)
    b.add(hull, name="hull")
    zd = sock(hull, "deck").z
    m = b.buf()
    # teak deck sheets, coachroof, cockpit
    m.loft([[(x, -y, z), (x, y, z), (x, y, z + 0.03), (x, -y, z + 0.03)] for x, y, z in ((-0.485 * L, 0.27 * beam, zd + 0.04), (-0.22 * L, 0.44 * beam, zd), (0, 0.465 * beam, zd),
            (0.2 * L, 0.385 * beam, zd + 0.095), (0.35 * L, 0.23 * beam, zd + 0.25), (0.45 * L, 0.08 * beam, zd + 0.38))], mat="timber")
    roof = lambda x, w, h, z: [(x, -w, z), (x, w, z), (x, w * 0.84, z + h), (x, w * 0.5, z + h * 1.12), (x, -w * 0.5, z + h * 1.12), (x, -w * 0.84, z + h)]
    m.loft([roof(-1.5, 1.15, 0.52, zd), roof(1.2, 1.10, 0.46, zd), roof(3.1, 0.62, 0.16, zd + 0.08)], mat="white")
    for s in (1, -1):
        m.beam((-1.2, s * 1.075, zd + 0.30), (1.0, s * 1.03, zd + 0.28), 0.05, 0.17, mat="glass")
        m.box((2.7, 0.30, 0.36), at=(-3.2, s * 0.98, zd), origin='b', mat="white")
        m.box((2.6, 0.34, 0.05), at=(-3.2, s * 0.80, zd + 0.22), origin='b', mat="trim")
        m.cyl(0.10, 0.18, axis='Z', at=(-2.2, s * 1.0, zd + 0.44), mat="metal", segs=8)
    m.box((2.7, 1.3, 0.03), at=(-3.2, 0, zd + 0.04), origin='b', mat="dark")
    m.box((0.05, 0.7, 0.45), at=(-1.55, 0, zd + 0.05), origin='b', mat="timber")
    m.extrude([(-1.15, 0.52), (-1.95, 0.52), (-1.95, 1.05), (-1.65, 1.12), (-1.35, 0.95)], 1.9, plane='XZ', at=(0, 0, zd), mat="trim")    # spray hood
    m.box((0.03, 1.4, 0.24), at=(-1.23, 0, zd + 0.78), rot=(0, 25, 0), mat="glass")
    m.cyl(0.42, 0.04, axis='X', at=(-4.1, 0, zd + 0.85), mat="metal", segs=14)                             # wheel
    m.box((0.14, 0.2, 0.75), at=(-3.95, 0, zd + 0.05), origin='b', mat="white")
    # rails
    pts = [(-0.485 * L, 0.29 * beam, zd + 0.05), (-0.22 * L, 0.465 * beam, zd), (0, 0.49 * beam, zd), (0.2 * L, 0.41 * beam, zd + 0.1), (0.35 * L, 0.255 * beam, zd + 0.27),
           (0.47 * L, 0.05 * beam, zd + 0.42)]
    for s in (1, -1):
        top = [(x, s * y, z + 0.65) for x, y, z in pts]
        m.pipe(top, 0.018, mat="metal", segs=4)
        for (x, y, z), t in zip(pts, top):
            m.tube((x, s * y, z), t, 0.018, mat="metal", segs=4)
    # mast, spreaders, stays
    mx, H = 0.075 * L, zd + 15.4
    bz = zd + 1.55
    m.tube((mx, 0, zd + 0.4), (mx, 0, H), 0.10, r2=0.07, mat="white", segs=8)
    bow, aft = (0.492 * L, 0, zd + 0.45), (-0.49 * L, 0, zd + 0.1)
    m.tube((mx, 0, H - 0.2), bow, 0.02, mat="metal", segs=4)
    m.tube((mx, 0, H - 0.1), aft, 0.015, mat="metal", segs=4)
    for s in (1, -1):
        last = (mx - 0.15, s * 0.465 * beam, zd)
        for z, w in ((zd + 5.6, 1.05), (zd + 10.2, 0.75)):
            m.beam((mx, 0, z), (mx - 0.1, s * w, z + 0.05), 0.05, 0.08, mat="white")
            m.tube(last, (mx - 0.1, s * w, z + 0.05), 0.013, mat="metal", segs=4)
            last = (mx - 0.1, s * w, z + 0.05)
        m.tube(last, (mx, 0, H - 0.3), 0.013, mat="metal", segs=4)
    m.box((0.10, 0.10, 0.14), at=(mx, 0, H), origin='b', mat="lens")
    _nav(b, 0.44 * L, 0.14 * beam, zd + 0.6, m)
    b.commit("outfit", m)

    def cloth(buf, rows, belly, t=0.03, mat="white"):
        """Sail from rows of (luff point, leech point); belly to port, where the boom is; two skins, smooth."""
        n, k = 8, len(rows)
        for side in (0, 1):
            v = []
            for i, (a, c) in enumerate(rows):
                ch = hypot(c[0] - a[0], c[2] - a[2])
                for q in range(n + 1):
                    f = q / n
                    v.append((a[0] + (c[0] - a[0]) * f, belly * ch * sin(pi * f ** 0.75) + (t if side else 0) * sin(pi * f), a[2] + (c[2] - a[2]) * f))
            fs = [(i * (n + 1) + q, i * (n + 1) + q + 1, (i + 1) * (n + 1) + q + 1, (i + 1) * (n + 1) + q) for i in range(k - 1) for q in range(n)]
            buf.raw(v, [tuple(reversed(f)) for f in fs] if side else fs, mat=mat, smooth=True)
    bl = 5.0
    j = b.joint("sail", "yaw", at=(mx, 0, bz), rot=(0, 0, -14 if sails else 0), min=-70, max=70, rate=6)
    m = b.buf()
    m.box((bl, 0.12, 0.16), at=(-bl / 2 - 0.08, 0, 0), mat="white")
    m.tube((-0.05, 0, -0.75), (-1.4, 0, -0.08), 0.03, mat="metal", segs=5)
    if sails:
        ht = H - bz - 0.7
        rows = [((-0.12, 0, 0.14 + ht * f), (-0.12 - (bl - 0.25) * (1 - f) ** 0.86 - 0.22 * (f > 0.98), 0, 0.14 + ht * f)) for f in (0, 0.18, 0.36, 0.54, 0.72, 0.88, 1.0)]
        cloth(m, rows[:-2], 0.09)
        cloth(m, rows[-3:], 0.09, mat="trim")            # coloured head
        for f in (0.2, 0.4, 0.6, 0.8):                   # battens
            z = 0.14 + ht * f
            x = -0.12 - (bl - 0.25) * (1 - f) ** 0.86
            m.tube((x * 0.55, 0.095 * abs(x), z), (x, 0.0, z), 0.025, mat="trim", segs=4)
    else:
        m.tube((-0.2, 0, 0.18), (-bl + 0.1, 0, 0.16), 0.17, r2=0.12, mat="trim", segs=8)
    b.commit("main", m, parent=j)
    m = b.buf()
    P = lambda f: (bow[0] + (mx - bow[0]) * f, 0, bow[2] + (H - 0.2 - bow[2]) * f)
    if sails:
        rows = []
        for f in (0.04, 0.2, 0.38, 0.56, 0.74, 0.92):
            a = P(f)
            rows.append((a, (a[0] - (bow[0] - mx + 0.7) * (0.92 - f) / 0.88 * 1.06 - 0.05, 0, a[2] + 0.02)))
        cloth(m, rows, 0.13)
        (a, c), (a1, c1) = rows[:2]                      # sun strip along the foot
        up = lambda p, q, f: tuple(p[i] + (q[i] - p[i]) * f for i in range(3))
        cloth(m, [(a, c), (up(a, a1, 0.25), up(c, c1, 0.25))], 0.133, t=0.05, mat="trim")
    else:
        m.tube(P(0.05), P(0.93), 0.09, r2=0.05, mat="trim", segs=6)
    b.commit("genoa", m)
    _flag(b, (-0.49 * L, 0.5, zd + 0.1), h=1.2)
    b.light("cockpit", "work", at=(-1.6, 0, zd + 1.3), yaw=180, pitch=-55, range=6)
    for n in ("waterline", "deck"):
        b.socket(n, at=tuple(sock(hull, n)))


@vehicle("Boat.Launch", show=[{}], tags=("marine",))
def boat_launch(b, length=11.0, beam=3.5):
    """Motor launch (harbour pilot / work boat): cabin with raked screen, open aft deck with rails, fender belt, radar arch.
    ORIGIN: underside of the hull at midships; draught 0.66 (socket `waterline`).  Rig: fan (radar), flag."""
    L, B = length, beam
    hull = hull_craft(kind='launch', length=L, beam=B)
    b.add(hull, name="hull")
    zd = sock(hull, "deck").z
    m = b.buf()
    m.box((0.36 * L, 0.80 * B, 0.03), at=(-0.31 * L, 0, zd), origin='b', mat="timber")
    # cabin trunk forward, wheelhouse, roof
    sec = lambda x, w, h, z: [(x, -w, z), (x, w, z), (x, w * 0.86, z + h), (x, -w * 0.86, z + h)]
    m.loft([sec(-1.35, 1.30, 0.72, zd), sec(1.8, 1.22, 0.74, zd), sec(3.35, 0.72, 0.40, zd + 0.16)], mat="white")
    zw = zd + 0.70
    x0, x1, w0, w1, h = -1.35, 1.55, 1.13, 1.00, 1.30
    m.loft([[(x0, -w0, zw), (x1, -w0, zw), (x1, w0, zw), (x0, w0, zw)], [(x0 + 0.05, -w1, zw + h), (x1 - 0.62, -w1, zw + h), (x1 - 0.62, w1, zw + h), (x0 + 0.05, w1, zw + h)]], mat="white")
    m.box((3.0, 2.45, 0.10), at=(-0.25, 0, zw + h), origin='b')
    m.box((2.3, 1.9, 0.08), at=(-0.25, 0, zw + h + 0.10), origin='b', mat="white")
    lean = degrees(atan2(w0 - w1, h))
    for s in (1, -1):
        for x, w in ((-0.80, 0.80), (0.20, 0.95)):
            m.box((w, 0.05, 0.72), at=(x, s * ((w0 + w1) / 2 - 0.012), zw + 0.68), rot=(lean * s, 0, 0), mat="glass")
        m.box((0.05, 0.86, 0.95), at=(x1 - 0.31, s * 0.48, zw + 0.67), rot=(0, -degrees(atan2(0.62, h)), 0), mat="glass")
        m.beam((0.2, s * 1.135, zd + 0.38), (1.5, s * 1.10, zd + 0.40), 0.05, 0.22, mat="glass")
        # rails
        pr = [(-0.49 * L, s * 0.44 * B, zd), (-0.26 * L, s * 0.465 * B, zd), (-0.02 * L, s * 0.48 * B, zd)]
        m.handrail(pr, h=0.75, t=0.035, post_every=1.0, mat="metal")
        fr = [(0.18 * L, s * 0.46 * B, zd + 0.10), (0.34 * L, s * 0.36 * B, zd + 0.38), (0.45 * L, s * 0.19 * B, zd + 0.66)]
        m.handrail(fr, h=0.62, t=0.03, post_every=1.0, mat="metal")
        for x in (-3.6, -1.6, 0.4):                      # fenders over the side
            m.cyl(0.13, 0.55, axis='Z', at=(x, s * (B / 2 + 0.12), zd - 0.45), mat="white", segs=8)
            m.tube((x, s * (B / 2 + 0.10), zd - 0.2), (x, s * 0.48 * B, zd + 0.10), 0.012, mat="dark", segs=4)
        # radar arch
        m.beam((-1.15, s * 1.0, zw + h + 0.05), (-1.45, s * 0.72, zw + h + 0.95), 0.22, 0.09, mat="white", up=(1, 0, 0))
        m.box((0.10, 0.16, 0.12), at=(0.85, s * 0.6, zw + h + 0.24), mat="lens")
        m.box((0.7, 0.42, 0.42), at=(-0.40 * L, s * 0.32 * B, zd), origin='b', mat="trim")
    m.box((0.24, 1.55, 0.09), at=(-1.45, 0, zw + h + 0.98), mat="white")
    m.box((0.05, 0.7, 1.55), at=(x0 - 0.01, 0.35, zd + 0.2), origin='b', mat="timber")
    m.box((1.1, 1.2, 0.36), at=(-0.28 * L, 0, zd), origin='b', mat="white")                               # engine box
    m.box((0.35, 0.9 * B, 0.08), at=(-0.515 * L, 0, zd - 0.78), mat="timber")                              # bathing platform
    m.tube((-1.45, 0, zw + h + 1.0), (-1.6, 0, zw + h + 2.6), 0.018, mat="white", segs=4)
    m.box((0.10, 0.10, 0.12), at=(-1.45, 0.55, zw + h + 1.02), origin='b', mat="beacon")
    _nav(b, 0.4, 1.24, zw + h + 0.12, m)
    b.commit("outfit", m)
    _radar(b, (-0.3, 0, zw + h + 0.18), 0.30)
    _flag(b, (-0.49 * L, 0, zd), h=1.3)
    b.light("search", "head", at=(0.9, 0, zw + h + 0.3), pitch=-6)
    b.light("deck", "wall", at=(-1.6, 0, zw + h + 0.8), yaw=180, pitch=-60)
    for n in ("waterline", "deck"):
        b.socket(n, at=tuple(sock(hull, n)))


@vehicle("Boat.Ferry", show=[{}, dict(ramp=-6.0, cars=0)], tags=("marine",))
def boat_ferry(b, length=62.0, beam=15.0, cars=14, ramp=52.0):
    """Double-ended car ferry: open car deck with four lanes, white side casings carrying a bridge deck with saloon and wheelhouse,
    a loading ramp at each end.  62 (69 with the ramps down) x 15.4 m.
    ORIGIN: flat of the bottom at midships; draught 2.3, car deck 4.0 above the origin (sockets `waterline`, `deck`).
    Rig: ramp, ramp2 (pitch of the bow and the stern ramp, -10 on the slip .. 60 raised), fan (radar), smoke, smoke2, flag."""
    L, B, D, T = length, beam, 4.0, 2.3
    m = b.buf()
    st = [(-0.5, .66, 2.9), (-0.42, .86, 1.3), (-0.30, 1.0, 0.15), (0.30, 1.0, 0.15), (0.42, .86, 1.3), (0.5, .66, 2.9)]
    def ring(t, k, zk, lo):
        h, c = B / 2 * k, B / 2 * k * 0.86
        f = max(0.0, min(1.0, (T - zk) / (D - zk)))
        w = c + (h - c) * f
        a, z0 = ((c, zk), T) if lo else ((w, max(T, zk)), None)
        q = [a, (w, T)] if lo else [a, (h, D)]
        return [(t * L, y, z) for y, z in q] + [(t * L, -y, z) for y, z in reversed(q)]
    m.loft([ring(t, k, min(z, T - 0.05), True) for t, k, z in st], mat="red")
    m.loft([ring(t, k, min(z, T - 0.05), False) for t, k, z in st])
    # rubbing strake, bulwarks, deck
    for s in (1, -1):
        for (t0, k0, _), (t1, k1, _) in zip(st[:-1], st[1:]):
            p, q = (t0 * L, s * B / 2 * k0, D - 0.15), (t1 * L, s * B / 2 * k1, D - 0.15)
            m.beam(p, q, 0.30, 0.30, mat="dark")
            i = lambda v, z: (v[0], v[1] - s * 0.12, z)
            m.beam(i(p, D + 0.55), i(q, D + 0.55), 0.14, 1.1, mat="body")
            m.beam(i(p, D + 1.12), i(q, D + 1.12), 0.24, 0.10, mat="trim")
    m.loft([[(t * L, y, z) for y, z in ((-B / 2 * k + 0.1, D), (B / 2 * k - 0.1, D), (B / 2 * k - 0.1, D + 0.03), (-B / 2 * k + 0.1, D + 0.03))] for t, k, _ in st], mat="roof")
    lane = 2.55
    for i in range(3):
        for x in range(-27, 28, 3):
            m.box((1.6, 0.14, 0.02), at=(x, (i - 1) * lane, D + 0.035), mat="white")
    for s in (1, -1):
        for e in (1, -1):
            m.box((0.5, 0.5, 0.6), at=(e * 0.475 * L, s * 4.75, D), origin='b', mat="accent")
            m.beam((e * 0.5 * L, s * 3.6, D), (e * 0.5 * L, s * 3.6, D + 2.4), 0.45, 0.5, mat="body", up=(1, 0, 0))          # ramp towers
            m.box((0.55, 0.6, 0.2), at=(e * 0.5 * L, s * 3.6, D + 2.4), origin='b', mat="trim")
    b.commit("hull", m)
    # side casings and bridge deck
    m = b.buf()
    zc, cl, cw = D + 5.0, 30.0, 1.75
    for s in (1, -1):
        y = s * (B / 2 - cw / 2 - 0.12)
        prof = [(-cl / 2, 0), (cl / 2, 0), (cl / 2 - 1.6, 5.0), (-cl / 2 + 1.6, 5.0)]
        m.extrude(prof, cw, plane='XZ', at=(0, y, D), mat="white")
        for i in range(8):
            m.cyl(0.32, 0.04, axis='Y', at=(-10.5 + 3 * i, s * (B / 2 - 0.10), D + 3.3), mat="glass", segs=10)
        m.box((cl - 3.2, 0.04, 0.45), at=(0, s * (B / 2 - 0.105), D + 4.45), mat="body")
        for x in (-7.5, 7.5):
            m.box((1.0, 0.05, 2.1), at=(x, s * (B / 2 - cw - 0.13), D + 0.1), origin='b', mat="trim")
        for x in range(-12, 13, 6):
            m.box((0.5, 0.06, 0.14), at=(x, s * (B / 2 - cw - 0.14), D + 4.3), mat="lens")
    m.box((26.5, B + 0.3, 0.35), at=(0, 0, zc - 0.05), origin='b', mat="white")
    z1 = zc + 0.30
    # saloon: glazed both sides and ends
    m.box((15.0, 10.6, 2.7), at=(0, 0, z1), origin='b', mat="white")
    m.box((15.8, 11.4, 0.22), at=(0, 0, z1 + 2.7), origin='b', mat="white")
    for s in (1, -1):
        m.box((13.6, 0.08, 1.15), at=(0, s * 5.31, z1 + 1.05), origin='b', mat="glass")
        for i in range(9):
            m.box((0.16, 0.12, 1.15), at=(-6.8 + 1.7 * i, s * 5.31, z1 + 1.05), origin='b', mat="white")
        m.box((0.08, 8.8, 1.15), at=(s * 7.51, 0, z1 + 1.05), origin='b', mat="glass")
        for i in range(6):
            m.box((0.12, 0.16, 1.15), at=(s * 7.51, -4.4 + 1.76 * i, z1 + 1.05), origin='b', mat="white")
        for y in (-3.4, -1.7, 0, 1.7, 3.4):              # benches on the open deck
            m.box((0.45, 1.3, 0.42), at=(s * 9.4, y, z1), origin='b', mat="timber")
            m.box((0.45, 1.3, 0.42), at=(s * 11.0, y, z1), origin='b', mat="timber")
    e, w = 13.05, B / 2 - 0.05
    m.handrail([(e, w, z1), (e, -w, z1), (-e, -w, z1), (-e, w, z1), (e, w, z1)], h=1.1, t=0.06, post_every=2.2, mat="white")
    z2 = z1 + 2.92
    m.handrail([(7.7, 5.5, z2), (7.7, -5.5, z2), (-7.7, -5.5, z2), (-7.7, 5.5, z2), (7.7, 5.5, z2)], h=1.0, t=0.05, post_every=2.4, mat="white")
    # wheelhouse sees both ways
    oct_ = lambda x, y, c, z: [(x, -y + c, z), (x, y - c, z), (x - c, y, z), (-x + c, y, z), (-x, y - c, z), (-x, -y + c, z), (-x + c, -y, z), (x - c, -y, z)]
    m.loft([oct_(2.3, 2.6, 0.9, z2), oct_(2.3, 2.6, 0.9, z2 + 1.05)], mat="white")
    m.loft([oct_(2.27, 2.57, 0.9, z2 + 1.05), oct_(2.52, 2.82, 0.95, z2 + 2.1)], mat="glass")
    for a, c in zip(oct_(2.32, 2.62, 0.9, z2 + 1.0), oct_(2.57, 2.87, 0.95, z2 + 2.12)):
        m.beam(a, c, 0.14, mat="white", up=(1, 0, 0))
    m.loft([oct_(2.85, 3.15, 1.0, z2 + 2.08), oct_(2.75, 3.05, 1.0, z2 + 2.3)], mat="body")
    for s in (1, -1):
        m.box((2.2, 1.3, 3.0), at=(0, s * 4.5, z2), origin='b', taper=(0.85, 0.85))                         # funnels
        m.box((2.0, 1.2, 0.5), at=(0, s * 4.5, z2 + 1.95), origin='b', mat="trim", taper=(0.96, 0.96))
        m.box((1.5, 0.8, 0.12), at=(0, s * 4.5, z2 + 3.0), origin='b', mat="dark")
        for x in (-4.6, 4.6):                            # life-raft canisters
            m.cyl(0.36, 1.3, axis='X', at=(x, s * 4.4, z2 + 0.55), mat="hivis", segs=10)
            m.box((0.9, 0.5, 0.22), at=(x, s * 4.4, z2), origin='b', mat="metal")
        m.box((0.3, 0.12, 0.3), at=(0.0, s * 3.12, z2 + 2.18), mat="red" if s > 0 else "leaf")
    mz = z2 + 7.0
    m.tube((0, 0, z2 + 2.3), (0, 0, mz), 0.14, r2=0.07, mat="white", segs=8)
    m.box((0.1, 2.4, 0.1), at=(0, 0, z2 + 5.6), mat="white")
    m.box((0.2, 0.2, 0.25), at=(0, 0, mz), origin='b', mat="lens")
    b.commit("superstructure", m)
    # ramps
    for i, a in enumerate((0, 180)):
        hinge = b.rig(b.empty(f"end_{i + 1}", at=((0.5 if a == 0 else -0.5) * L, 0, D), rot=(0, 0, a)), name=f"end_{i + 1}")
        j = b.joint("ramp" if a == 0 else "ramp2", "pitch", at=(0.12, 0, 0.0), rot=(0, -ramp, 0), parent=hinge, min=-10, max=60, rate=8)
        r = b.buf()
        r.box((4.6, 6.4, 0.22), at=(2.3, 0, -0.12), mat="roof")
        r.extrude([(4.55, -0.23), (5.4, -0.18), (5.4, -0.12), (4.55, 0.0)], 6.2, plane='XZ', mat="metal")
        for s in (1, -1):
            r.box((4.6, 0.14, 0.5), at=(2.3, s * 3.2, 0.05), mat="accent")
            r.box((0.3, 0.24, 0.4), at=(4.2, s * 3.2, 0.1), mat="trim")
        for k in range(7):
            r.box((0.08, 5.8, 0.03), at=(0.6 + 0.62 * k, 0, 0.0), mat="metal")
        for y in range(-3, 3):
            r.box((0.03, 0.9, 0.12), at=(5.41, y + 0.5, -0.16), mat="red" if y % 2 else "white")
        b.commit(f"ramp_{i + 1}", r, parent=j)
    # traffic on deck
    mats = ("red", "white", "trim", "accent", "metal", "white")
    slot = [(x, y) for x in (23.6, 18.0, 12.4, -12.4, -18.0, -23.6) for y in (3.85, 1.28, -1.28, -3.85)]
    gap = {0, 6, 9, 13, 16, 19, 22, 23}
    n = 0
    for i, (x, y) in enumerate(slot):
        if n >= cars or i in gap:
            continue
        b.add(car_body(style='estate' if i % 3 == 1 else 'hatch', mat=mats[(i * 5 + i // 4) % 6], wheels=True, lights=False), at=(x + 0.35 * ((i * 7) % 3 - 1), y, D + 0.03), name=f"car_{n + 1}")
        n += 1
    _radar(b, (1.2, 0, z2 + 2.3), 0.6)
    _smoke(b, (0, 4.5, z2 + 3.3), rate=0.3)
    _smoke(b, (0, -4.5, z2 + 3.3), rate=0.3, n=2)
    _flag(b, (-12.9, 0, z1), h=2.4)
    for s in (1, -1):
        b.light(f"deck_{'f' if s > 0 else 'a'}", "flood", at=(s * 13.2, 0, zc - 0.2), yaw=0 if s > 0 else 180, pitch=-40)
        b.light(f"saloon_{'f' if s > 0 else 'a'}", "wall", at=(s * 7.9, 0, z1 + 2.5), yaw=0 if s > 0 else 180, pitch=-50)
    b.light("car_deck", "wall", at=(0, 0, D + 4.7), pitch=-88, range=16)
    b.socket("waterline", at=(0, 0, T))
    b.socket("deck", at=(0, 0, D))
