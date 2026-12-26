"""Special trucks: V.Truck.Auger (truck-mounted auger drill rig), V.Truck.Crane (loader-crane flatbed),
V.Truck.Water (water cart), V.Truck.Lowbed (prime mover + low-loader).

All four stand on A.Truck.CabChassis (mvk.assemblies.road), like every other V.Truck.*: frame, axles, cab,
mudguards, fuel tank / battery box / air tanks, underrun bar or fifth wheel come from there.  They are built
in TRUCK coordinates (x=0 at the front axle, z=0 ground) under one root empty, which is then slid so that the
vehicle origin is at the middle of the bare truck (or of the whole combination)."""
from math import radians, sin, cos, hypot
from mathutils import Vector, Matrix
from mvk.core import vehicle, STD, sock, sockets, coll_bounds, local_matrix
from mvk.assemblies.road import truck_cab_chassis, truck_cab
from mvk.parts.chassis import chassis_trailer_lowbed, landing_gear
from mvk.parts.wheels import axle_truck
from mvk.parts.bodies import body_flatbed, body_tank
from mvk.parts.containers import container_iso
from mvk.parts.implements import auger
from mvk.vehicles.crawler import bulldozer
from mvk.parts.special import outrigger, crane_loader, mast_auger, _ram

ZT = STD["FRAME_TOP"]
DOZER = dict(length=3.7, track_h=1.15, track_w=0.56, gauge=1.9, blade_w=2.9, blade_h=1.3, blade='SU', ripper=0, blade_lift=0.4)
TYRE_R = STD["ROAD_TIRE_D"] / 2
HALF_W = STD["ROAD_W"] / 2


class _Truck:
    """A.Truck.CabChassis under a root empty, in truck coordinates."""

    def __init__(self, b, **kw):
        self.b = b
        self.cc = truck_cab_chassis(**kw)
        self.root = b.empty("root")
        self.marks = []
        self.inst = b.add(self.cc, parent=self.root, name="cab_chassis")
        self.mn, self.mx = coll_bounds(self.cc)
        self.cab = truck_cab(kw.get("cab", "cabover"))
        self.cab_top = ZT + coll_bounds(self.cab)[1].z           # highest point of the cab (roof / beacon bar)
        self.roof = self.S("roof").z
        self.cb = self.S("cab_back").x
        self.tail = self.S("rear").x
        self.bogie = self.S("axle_rear").x
        # side-mounted frame equipment of the rolling chassis (fuel tank, battery box, air tanks, exhaust,
        # second steer axle): how far back it reaches, and where the rear mudguards start
        ch = next(o for o in self.cc.objects if o.name.endswith(":chassis")).instance_collection
        self.gear_min = self.cb
        self.guard_front = self.bogie + TYRE_R
        for o in ch.objects:
            if o.instance_type != 'COLLECTION' or o.instance_collection is None:
                continue
            key = o.name.split(":")[-1]
            a, c = coll_bounds(o.instance_collection)
            xs = [(o.matrix_basis @ Vector((x, 0, 0))).x for x in (a.x, c.x)]
            if key in ("tank_fuel", "battery", "air_tanks", "exhaust", "guard_steer_2", "axle_steer_2"):
                self.gear_min = min(self.gear_min, min(xs))
            elif key == "guard_rear":
                self.guard_front = max(xs)

    def S(self, name):
        """Socket of the cab-chassis (truck coordinates)."""
        return sock(self.cc, name)

    def add(self, coll, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0, name=None):
        return self.b.add(coll, at=at, rot=rot, scale=scale, name=name, parent=self.root)

    def P(self, inst, name):
        """Socket of an instance added with self.add (truck coordinates)."""
        return (inst.matrix_basis @ sockets(inst.instance_collection)[name]).translation.copy()

    def commit(self, name, buf):
        return self.b.commit(name, buf, parent=self.root)

    def socket(self, name, at, rot=(0, 0, 0)):
        """Declare a socket in truck coordinates (created by finish(), once the root offset is known)."""
        self.marks.append((name, Vector(at), rot))

    def finish(self, x_front=None, x_rear=None):
        """Slide the root so that the middle of x_rear .. x_front (default: the bare cab-chassis) is at x=0."""
        x_front = self.mx.x if x_front is None else x_front
        x_rear = self.mn.x if x_rear is None else x_rear
        self.root.matrix_basis.translation.x = -(x_front + x_rear) / 2
        off = Vector((-(x_front + x_rear) / 2, 0, 0))
        self.socket("front", (x_front, 0, 0))
        self.socket("rear", (x_rear, 0, 0), rot=(0, 0, 180))
        self.socket("hitch", self.S("hitch"))
        self.socket("cab_roof", self.S("roof"))
        for name, p, rot in self.marks:
            self.b.socket(name, at=tuple(p + off), rot=rot)


def _hood(m, x0, x1, y0, y1, z, h):
    """Engine-driven power unit under a sheet-metal hood standing on a deck at z: louvred side doors,
    radiator grille on the front (+X) end, exhaust stack with a rain cap, air cleaner."""
    L, W = x0 - x1, y1 - y0
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    m.box((L - 0.06, W, h - 0.08), at=(xc, yc, z), origin='b', mat="body")
    m.box((L, W + 0.04, 0.08), at=(xc, yc, z + h - 0.08), origin='b', mat="body", taper=(0.97, 0.9))
    n = 1
    dl = (L - 0.2) / n
    for i in range(n):
        x = x1 + 0.1 + dl * (i + 0.5)
        for y in (y0 - 0.012, y1 + 0.012):
            m.box((dl - 0.10, 0.03, h - 0.45), at=(x, y, z + 0.22), origin='b', mat="dark")
    m.box((0.03, W - 0.3, h - 0.40), at=(x0 - 0.02, yc, z + 0.20), origin='b', mat="dark")        # radiator
    xs = x1 + 0.35
    m.cyl(0.07, 0.75, axis='Z', at=(xs, y0 + 0.30, z + h + 0.375), mat="metal", segs=6)          # stack
    m.box((0.22, 0.20, 0.03), at=(xs + 0.03, y0 + 0.30, z + h + 0.76), rot=(0, -20, 0), mat="dark")
    m.cyl(0.13, 0.30, axis='Z', at=(xs + 0.45, y1 - 0.30, z + h + 0.15), mat="dark", segs=8)     # air cleaner


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Auger", show=[{}, dict(mast_angle=0.0), dict(config="8x4", depth=2.5)])
def truck_auger(b, mast_angle=90.0, depth=-0.3, mast=9.0, auger_d=0.6, auger_len=5.0, outriggers=None,
                config="6x4", steer=0.0):
    """Truck-mounted auger drill rig (foundation / pole-hole / shallow blast-hole drill, Texoma / Watson /
    Soilmec truck-rig class) on a low-cab A.Truck.CabChassis, 6x4 or 8x4: flat deck (P.Body.Flatbed),
    engine-driven power unit under a hood behind the cab, hydraulic tank, hose reel, control console,
    auger rack along the left deck edge, pivot tower at the tail carrying a P.Mast.Drill in a sliding
    carrier with a P.Auger on its rotary head, one raising cylinder, a travel rest behind the cab and a
    P.Outrigger stabiliser beam under the tail, behind the bogie (clear of the driveline).
    Raising the mast also slides it down in its carrier until its foot stands on a pad on the ground -
    with the two stabiliser pads that is the rig's three-point drilling stance.
    For travel (mast_angle < 10) the mast lies forward over the cab, its crown sheaves just ahead of the
    windscreen, and the auger rides in the deck rack instead of on the rotary head.
    ORIGIN: on the ground at the middle of the bare truck (sun visor to underrun bar; the origin does not
    move with the mast pose).
    Overall (6x4, defaults): travel 9.5 L x 2.55 W (2.65 mirrors) x 4.12 H, the mast overhanging the
    visor by 0.25 m and the underrun bar by 0.16 m; drilling (mast_angle=90) 10.3 L from the visor to the
    auger, mast top 9.6 m, 5.0 m over the stabiliser pads.  8x4: 0.5 m longer (8.7k tris).
    Params: mast_angle 0 (stowed forward over the cab) .. 90 (vertical); depth = auger tip below ground
    in metres when the mast is up (negative = hanging above ground; limited by the head travel to about
    auger_len - 1.2); mast = mast height (8 - 12); auger_d (0.4 - 0.8: larger flights would foul the
    mast face, 0.41 m from the tool axis), auger_len (<= 0.7*mast); outriggers = None (auto: down when
    the mast is raised) or 0..1 extension; config '6x4' | '8x4'; steer (front wheels, degrees).
    RIG: mast (pitch; drives only within the pose, 0..60 stowed, 75..90 raised), drill (up: height of the rotary head on
    the mast; auger tip depth = auger_len + 0.2 - drill, about), spin (yaw of the auger), tip.
    Sockets: drill (ground point on the auger axis when the mast is vertical), auger_tip, mast_top,
    mast_pivot, deck (free deck centre), hitch, front, rear, cab_roof."""
    if config not in ("6x4", "8x4"):
        raise ValueError("Truck.Auger config must be '6x4' or '8x4'")
    mast_angle = max(0.0, min(90.0, float(mast_angle)))
    mast = max(8.0, min(12.0, float(mast)))
    auger_d = max(0.4, min(0.8, float(auger_d)))
    auger_len = min(auger_len, 0.7 * mast)
    t = _Truck(b, config=config, cab="low", wheelbase=5.0 if config == "6x4" else 5.5, rear_overhang=2.4,
               exhaust=False, steer=steer)
    tail, cb = t.tail, t.cb
    # deck
    xb = t.S("body").x
    deckc = body_flatbed(length=round(xb - tail, 2), headboard=False)
    t.add(deckc, at=((xb + tail) / 2, 0, ZT), name="deck")
    zd = ZT + sock(deckc, "deck").z
    # ---- mast geometry.  The pivot P sits on the tail tower.  The mast (section sw, foot pin at its
    # origin) hangs in a carrier on the pivot: its axis is `e` off the pivot and its foot `a` (+ `slide`
    # when raised) beyond it.
    sw = 0.6
    k = sw / 0.8
    e = sw / 2 + 0.16
    xp = tail + 0.12
    x_cf = t.mx.x - 0.24                                   # top of the windscreen (the visor reaches mx.x)
    crown0, crown_r, crown_drop = mast + 0.1 * k, 0.33 * k, 0.51 * k + 0.13
    a = max(0.2, min(2.0, xp + crown0 - crown_r - x_cf))   # stowed: crown just ahead of the windscreen
    over_cab = xp - a + crown0 - crown_r < x_cf - 0.02     # short masts: the crown sheaves lie over the roof
    zs = t.cab_top + 0.05 + (crown_drop if over_cab else sw / 2 + 0.07)        # mast axis height when stowed
    zp = zs - e
    z_foot = 0.30                                          # foot pin above ground when the mast is up
    slide = max(0.0, zp - a - z_foot) * max(0.0, min(1.0, (mast_angle - 60.0) / 30.0))
    raised = mast_angle >= 45
    stowed = mast_angle < 10
    hx = auger_len - depth - z_foot + 0.7 * k if raised else 0.5 * mast
    hx = max(1.6 * k, min(0.88 * mast, hx))
    on_rack = stowed and (xb - tail) >= auger_len + 0.5
    mastc = mast_auger(height=mast, head=round(hx, 2), section=sw, auger_d=auger_d, auger_len=auger_len, tool=not on_rack)
    lo_a, hi_a = (0, 60) if mast_angle <= 60 else (75, 90)       # past 60 deg the mast also slides down to its foot pad
    piv = b.joint("mast", "pitch", at=(xp, 0, zp), rot=(0, -mast_angle, 0), parent=t.root, min=min(lo_a, mast_angle), max=hi_a,
                  rate=4)
    mi = b.add(mastc, at=(-a - slide, 0, e), parent=piv, name="mast")
    Mm = piv.matrix_basis @ mi.matrix_basis                # mast -> truck coordinates
    augc = auger(length=auger_len, d=auger_d)
    y_rack = HALF_W - auger_d / 2 - 0.06
    if on_rack:
        au = t.add(augc, at=(xb - 0.25, y_rack, zd + auger_d / 2 + 0.06), rot=(0, 90, 0), name="auger")
        tip = t.P(au, "tip")
    else:
        tip = (Mm @ sockets(mastc)["tool"] @ sockets(augc)["tip"]).translation
    # mast carrier on the pivot: slide beam under the mast belly, pivot cheeks, raising-cylinder lug
    zb = e - sw / 2 - 0.04                                 # underside of the mast chords
    lug = (1.2, 0.0, zb - 0.16)
    c = b.buf()
    c.box((2.1, sw + 0.10, 0.10), at=(0.6, 0, zb - 0.10), origin='b', mat="metal")
    for s in (1, -1):
        c.extrude([(-0.32, zb), (0.32, zb), (0.13, -0.14), (-0.13, -0.14)], 0.05, plane='XZ',
                  at=(0, s * (sw / 2 + 0.085), 0), mat="metal")
    c.extrude([(lug[0] - 0.22, zb - 0.10), (lug[0] + 0.22, zb - 0.10), (lug[0] + 0.07, lug[2] - 0.08),
               (lug[0] - 0.07, lug[2] - 0.08)], 0.16, plane='XZ', mat="metal")
    b.commit("carrier", c, parent=piv)
    m = b.buf()
    # pivot tower: two A-frame cheek plates, pin, cross tube
    yt = sw / 2 + 0.20
    prof = [(xp + 1.7, zd), (xp - 0.02, zd), (xp - 0.16, zp - 0.08), (xp - 0.10, zp + 0.16), (xp + 0.16, zp + 0.12)]
    for s in (1, -1):
        m.extrude(prof, 0.07, plane='XZ', at=(0, s * yt, 0), mat="body")
    m.cyl(0.09, 2 * yt + 0.22, axis='Y', at=(xp, 0, zp), mat="metal", segs=6)
    m.tube((xp + 0.75, -yt, zd + 0.45), (xp + 0.75, yt, zd + 0.45), 0.07, mat="body", segs=6)
    # raising cylinder: deck bracket -> lug under the mast carrier
    p0 = (xp + 2.7, 0.0, zd + 0.20)
    p1 = piv.matrix_basis @ Vector(lug)

    def lug_at(a):
        return Vector((xp + lug[0] * cos(radians(a)) - lug[2] * sin(radians(a)), 0,
                       zp + lug[0] * sin(radians(a)) + lug[2] * cos(radians(a))))
    _ram(b, "ram_mast", p0, p1, 0.10, [(lug_at(a) - Vector(p0)).length for a in range(0, 91, 10)], t.root, piv)
    m.extrude([(p0[0] - 0.28, zd), (p0[0] + 0.28, zd), (p0[0] + 0.08, zd + 0.30), (p0[0] - 0.08, zd + 0.30)], 0.30,
              plane='XZ', mat="metal")
    # mast foot pad on the ground when the mast is up
    if mast_angle >= 80:
        foot = Mm.translation
        m.tube((foot.x, 0, foot.z), (foot.x, 0, 0.06), 0.06, mat="metal", segs=4)
        m.box((0.55, 0.55, 0.06), at=(foot.x, 0, 0), origin='b', mat="dark", taper=(0.85, 0.85))
    # travel rest behind the cab
    xr = xb - 0.16
    zr = zs - sw / 2 - 0.06 * k - 0.03
    for s in (1, -1):
        m.beam((xr, s * 0.46, zd), (xr, s * 0.46, zr), 0.09, mat="body", up=(1, 0, 0))
        m.beam((xr - 0.6, s * 0.46, zd), (xr, s * 0.46, zr - 0.5), 0.06, mat="body", up=(0, 1, 0))
    m.extrude([(-0.51, -0.09), (0.51, -0.09), (0.51, 0.0), (sw / 2 + 0.13, 0.0), (sw / 2 + 0.07, 0.20), (sw / 2 + 0.07, 0.0),
               (-sw / 2 - 0.07, 0.0), (-sw / 2 - 0.07, 0.20), (-sw / 2 - 0.13, 0.0), (-0.51, 0.0)], 0.12, plane='YZ',
              at=(xr, 0, zr), mat="accent")                    # rest saddle
    # power unit hood (right of the auger rack), hydraulic tank, hose reel, control console
    x_pu = xb - 0.85
    pu_len = 1.7
    y_hood = y_rack - auger_d / 2 - 0.10
    _hood(m, x_pu, x_pu - pu_len, -1.08, min(0.62, y_hood), zd, 1.15)
    xh = x_pu - pu_len - 0.65
    m.box((0.9, 0.72, 0.85), at=(xh, -0.80, zd), origin='b', mat="metal")
    m.cyl(0.30, 0.34, axis='Y', at=(xh - 0.85, -0.90, zd + 0.36), mat="dark", segs=8)
    xc = xp + 1.95
    m.box((0.50, 0.36, 1.05), at=(xc, -1.02, zd), origin='b', mat="accent", taper=(1.0, 0.6))
    # auger rack: two cradles on the left deck edge
    r = auger_d / 2
    for x in (xb - 0.9, xb - 0.25 - auger_len + 1.0):
        m.extrude([(-r - 0.08, 0), (r + 0.08, 0), (r + 0.08, 0.30), (r, 0.30), (0, 0.06), (-r, 0.30), (-r - 0.08, 0.30)],
                  0.10, plane='YZ', at=(x, y_rack, zd), mat="accent")
    t.commit("rig", m)
    # stabiliser beam under the frame tail, behind the bogie (the mast foot pad is the third support)
    ext = (1.0 if raised else 0.0) if outriggers is None else float(outriggers)
    zo = ZT - STD["FRAME_H"]
    kw = dict(span=4.6, extend=ext, mount_z=round(zo, 3), width=2.5, pad=0.4)
    x_rear = max(t.bogie - STD["TANDEM_SPACING"] / 2 - TYRE_R - 0.48, tail + 0.50)
    t.add(outrigger(**kw), at=(x_rear, 0, zo), name="outrigger")
    tool_x = xp - e - (sw / 2 + 0.55 * k)
    t.socket("drill", (tool_x, 0, 0))
    t.socket("auger_tip", tip)
    t.socket("mast_top", (Mm @ sockets(mastc)["top"]).translation)
    t.socket("mast_pivot", (xp, 0, zp))
    t.socket("deck", ((xh - 0.45 + xp + 1.7) / 2, 0.2, zd))
    t.finish()


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Crane", show=[{}, dict(pose='work', slew=90.0, load='container'), dict(load='lifting', slew=100.0),
                              dict(pose='reach', slew=180.0, reach=12.0)])
def truck_crane(b, pose='stowed', slew=0.0, load=None, reach=8.0, steer=0.0):
    """Crane truck: 6x4 cab-over A.Truck.CabChassis with a knuckle-boom loader crane (P.Crane.Loader)
    0.8 m behind the cab on a P.Outrigger stabiliser beam, P.Body.Flatbed with container twist locks,
    optional 20 ft box.
    ORIGIN: on the ground at the middle of the bare truck (sun visor to underrun bar).
    Overall: 9.6 L x 2.55 W (2.8 mirrors) x 3.69 H (crane folded); stabiliser pads 5.0 m apart when working.
    Params: pose 'stowed' | 'work' | 'reach' | 'lift' (P.Crane.Loader poses; the stabilisers go down
    in the working poses, for travel their legs are fully retracted under the beam ends); slew
    (degrees, 0 = boom over the cab towards the front, 90 = to the left, 180 = over the deck);
    load = None | 'container' (a 20 ft ISO box locked on the deck; a working pose that would swing the
    boom through the box - slew within 60 deg of 180 - is replaced by the high 'lift' pose) | 'lifting'
    (the box hangs from the hook on a four-leg sling; forces the 'lift' pose); reach (crane size, 6-12);
    steer (front wheels, degrees).
    RIG: as P.Crane.Loader (slew, boom, stick, extend .., hoist, tip); cargo (load='lifting': box and sling).
    Sockets: deck (deck-top centre), hook, crane (crane base), hitch, front, rear, cab_roof."""
    if load not in (None, 'container', 'lifting'):
        raise ValueError("Truck.Crane load must be None, 'container' or 'lifting'")
    cb = sock(truck_cab("cabover"), "back").x
    xcr = cb - 0.80                                          # crane slew axis behind the cab wall
    x_deck0 = xcr - 0.45
    deck_len = 6.3
    tail = x_deck0 - deck_len
    ro = 2.3
    t = _Truck(b, config="6x4", cab="cabover", wheelbase=round(-tail - ro, 3), rear_overhang=ro, exhaust=False,
               steer=steer)
    deckc = body_flatbed(length=deck_len, headboard=False, containers=True)
    dk = t.add(deckc, at=(x_deck0 - deck_len / 2, 0, ZT), name="deck")
    zd = ZT + sock(deckc, "deck").z
    slew = float(slew)
    over_deck = abs((slew - 180.0 + 180.0) % 360.0 - 180.0) < 60.0
    cp = pose
    if load == 'lifting' or (load == 'container' and pose in ('work', 'reach') and over_deck):
        cp = 'lift'
    work = cp != 'stowed'
    sec, pack = 0.28, 0.08
    zo = ZT + pack + sec
    oc = outrigger(span=5.0, extend=1.0 if work else 0.0, mount_z=round(zo, 3), width=2.5, section=sec, pad=0.4,
                   stow_clear=9.0)
    t.add(oc, at=(xcr, 0, zo), name="outrigger")
    cr = crane_loader(pose=cp, slew=slew, reach=reach)
    ci = t.add(cr, at=(xcr, 0, zo), name="crane")
    hook = t.P(ci, "hook")
    m = b.buf()
    for s in (1, -1):                                        # packers between the rails and the beam
        m.box((0.36, 0.12, pack), at=(xcr, s * (STD["FRAME_W"] / 2 - 0.06), ZT), origin='b', mat="dark")
    if load == 'container':
        t.add(container_iso(length=20), at=t.P(dk, "cont20"), name="container")
    elif load == 'lifting':
        box = container_iso(length=20)
        sling = 1.1
        zc = hook.z - sling - STD["CONT_H"]
        hang = b.rig(b.empty("cargo", parent=t.root), name="cargo", mount="hoist")
        b.add(box, at=(hook.x, hook.y, zc), name="container", parent=hang)
        sl = b.buf()
        for sx in (1, -1):
            for sy in (1, -1):
                sl.tube((hook.x, hook.y, hook.z + 0.05), (hook.x + sx * (STD["CONT_L20"] / 2 - 0.08),
                                                         hook.y + sy * (STD["CONT_W"] / 2 - 0.08),
                                                         zc + STD["CONT_H"]), 0.022, mat="dark", segs=4)
        b.commit("sling", sl, parent=hang)
    t.commit("glue", m)
    t.socket("deck", (x_deck0 - deck_len / 2, 0, zd))
    t.socket("crane", (xcr, 0, zo))
    t.socket("hook", hook)
    t.finish()


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Water", show=[{}, dict(spray=True, cannon_yaw=40.0)])
def truck_water(b, length=5.6, d=2.4, cannon=True, cannon_yaw=0.0, spray=False, steer=0.0):
    """Water cart (mine / construction dust-suppression truck, ~17 000 L): 6x4 cab-over A.Truck.CabChassis
    with a low elliptical P.Body.Tank (2.4 wide x 1.73 high), PTO pump box on the right frame side ahead
    of the bogie with a suction coupling, delivery pipe to a rear spray bar with four fan nozzles plus a
    side spray head on each rear corner, a fill funnel on the tank top and a remote water cannon
    (monitor) on a pedestal at the front of the tank.
    ORIGIN: on the ground at the middle of the bare truck (sun visor to underrun bar).
    Overall: 8.6 L x 2.55 W (2.8 mirrors) x 3.0 H at the tank top (handrail 3.46, cannon 3.6, exhaust stack 3.66).
    Params: length, d (tank length and width; the section is d x 0.72 d), cannon, cannon_yaw (degrees,
    + = left), spray (True = the spray fans and the cannon jet are drawn as glass-tinted water), steer.
    RIG: cannon (yaw), spray (cannon nozzle; the jet leaves along its +X), spray2 (rear bar, likewise).
    Sockets: fill (top fill funnel), spray_bar (centre of the rear spray bar), cannon (nozzle), pump
    (suction coupling on the right), hitch, front, rear, cab_roof."""
    cabk = "cabover"
    xb_rel = sock(truck_cab(cabk), "back").x - 0.62         # A.Chassis.Truck 'body' socket with the stack
    aft = 0.34 * length                                     # bogie centre ahead of the tank's rear end
    t = _Truck(b, config="6x4", cab=cabk, wheelbase=round(-(xb_rel - length) - aft, 3), rear_overhang=round(aft + 0.25, 3),
               steer=steer)
    tc = body_tank(length=length, d=d, section="ellipse", compartments=1, placards=False)
    body = t.S("body")
    ti = t.add(tc, at=(body.x - sock(tc, "front").x, 0, body.z), name="tank")
    top, rear, front = t.P(ti, "top"), t.P(ti, "rear"), t.P(ti, "front")
    xt = t.tail
    m = b.buf()
    # pump box on the right frame side, in the free stretch between the frame equipment and the rear mudguard
    x0, x1 = t.gear_min - 0.06, t.guard_front + 0.06
    pl = max(0.4, min(0.7, x0 - x1))
    xp = (x0 + x1) / 2
    yp = -(STD["FRAME_W"] / 2 + 0.04)
    zp = 0.46
    m.box((pl, 0.66, 0.50), at=(xp, yp - 0.33, zp), origin='b', mat="metal")
    m.box((pl - 0.1, 0.03, 0.34), at=(xp, yp - 0.67, zp + 0.08), origin='b', mat="dark")
    m.cyl(0.08, 0.14, axis='Y', at=(xp, yp - 0.72, zp + 0.14), mat="accent", segs=8)              # suction coupling
    m.pipe([(xp, yp - 0.3, zp + 0.5), (xp, yp - 0.3, ZT + 0.22)], 0.07, mat="dark", segs=6)       # tank -> pump
    # delivery pipe along the frame to the rear spray bar
    zs = 0.95
    m.pipe([(xp - pl / 2, yp - 0.04, zp + 0.36), (xt + 0.15, yp - 0.04, zp + 0.36), (xt - 0.12, yp - 0.04, zs)], 0.045,
           mat="metal", segs=6)
    m.tube((xt - 0.12, -1.2, zs), (xt - 0.12, 1.2, zs), 0.06, mat="metal", segs=6)
    for y in (-0.39, 0.39):
        m.tube((xt + 0.02, y, ZT - 0.10), (xt - 0.12, y, zs), 0.04, mat="metal", segs=5)          # bar brackets
    heads = (-1.1, -0.4, 0.4, 1.1)
    for y in heads:
        m.cyl(0.09, 0.14, axis='X', at=(xt - 0.20, y, zs), mat="dark", segs=8, r2=0.13)
    for s in (1, -1):                                                                               # side spray heads
        m.cyl(0.08, 0.14, axis='Y', at=(xt - 0.12, s * 1.24, zs), mat="dark", segs=8, r2=0.12 if s > 0 else None)
    # fill funnel on the tank top near the rear
    xf = rear.x + 1.1
    m.cyl(0.24, 0.22, axis='Z', at=(xf, 0, top.z + 0.09), mat="metal", segs=10, r2=0.33)
    m.cyl(0.34, 0.03, axis='Z', at=(xf, 0, top.z + 0.21), mat="dark", segs=10)
    t.socket("fill", (xf, 0, top.z + 0.23))
    t.socket("spray_bar", (xt - 0.20, 0, zs))
    b.rig(b.empty("spray2", at=(xt - 0.26, 0, zs), rot=(0, 0, 180), parent=t.root), name="spray2")
    t.socket("pump", (xp, yp - 0.79, zp + 0.14))
    w = b.buf()
    if spray:
        for y in heads:
            w.raw([(xt - 0.26, y, zs), (xt - 2.6, y - 0.9, 0.02), (xt - 2.6, y + 0.9, 0.02),
                   (xt - 1.5, y - 0.5, 0.75), (xt - 1.5, y + 0.5, 0.75)],
                  [(0, 3, 4), (3, 1, 2, 4)], mat="glass")
        for s in (1, -1):
            w.raw([(xt - 0.12, s * 1.30, zs), (xt + 0.6, s * 3.0, 0.02), (xt - 1.0, s * 3.0, 0.02)], [(0, 1, 2)],
                  mat="glass")
    if cannon:
        xc = front.x - 0.55
        zc = top.z
        m.cyl(0.10, 0.34, axis='Z', at=(xc, 0, zc + 0.07), mat="metal", segs=8)
        m.box((0.5, 0.5, 0.04), at=(xc, 0, zc - 0.08), origin='b', mat="dark")
        el = radians(14)
        cj = b.joint("cannon", "yaw", at=(xc, 0, zc + 0.28), rot=(0, 0, cannon_yaw), parent=t.root, min=-170, max=170, rate=25)
        d1, p1 = (cos(el), 0, sin(el)), (1.15 * cos(el), 0, 1.15 * sin(el))
        c = b.buf()
        c.tube((0, 0, 0), p1, 0.07, mat="accent", segs=8, r2=0.045)
        c.cyl(0.11, 0.20, axis='Z', mat="accent", segs=8)
        b.commit("cannon", c, parent=cj)
        b.rig(b.empty("spray", at=p1, rot=(0, -14, 0), parent=cj), name="spray")
        t.socket("cannon", cj.matrix_basis @ Vector(p1))
        if spray:
            z0 = zc + 0.28
            pts = [p1] + [(p1[0] + d1[0] * q, 0, max(0.05 - z0, p1[2] + d1[2] * q - 0.062 * q * q)) for q in (2, 4, 6, 8, 9.5)]
            jet = b.buf()
            for i, (q0, q1) in enumerate(zip(pts[:-1], pts[1:])):
                jet.tube(q0, q1, 0.04 + 0.025 * i, mat="glass", segs=5, r2=0.04 + 0.025 * (i + 1))
            b.commit("jet", jet, parent=cj)
    t.commit("glue", m)
    if spray:
        t.commit("water", w)
    t.finish()


# ----------------------------------------------------------------------------------------------
@vehicle("Truck.Lowbed", show=[{}, dict(load='dozer'), dict(articulation=25.0, axles=2, length=12.5, well=5.0)])
def truck_lowbed(b, articulation=0.0, length=14.5, well=5.7, axles=3, sleeper=False, steer=0.0, load=None):
    """Heavy-haul low-loader combination, empty or (load='dozer') with a 20 t bulldozer chained down in the well: 6x4 conventional prime mover (A.Truck.CabChassis,
    tractor=True) coupled at its fifth wheel to a P.Chassis.Trailer.Lowbed on a tri-axle bogie of
    P.Axle.Truck, landing legs raised; headache rack with beacons and a chain box on the tractor (kept
    outside the swing circle of the gooseneck nose), OVERSIZE board on the bumper.
    ORIGIN: on the ground at the centre of the straight combination (bumper to trailer tail).
    Overall (defaults): 19.1 L x 2.55 W x 3.87 H (stacks); well deck 5.7 m long, 0.6 m above ground.
    Params: articulation (trailer yaw about the kingpin, degrees, clamped to +-75; rotation about +Z:
    + = the trailer tail swings towards -Y, the right-hand side), length / well / axles (trailer, see
    P.Chassis.Trailer.Lowbed), sleeper (sleeper cab), steer (front wheels, degrees).
    RIG: hitch (yaw of the trailer = articulation), cargo (the load).
    Sockets: load (centre of the well deck top; rotated with the trailer), deck_rear (front of the
    raised rear deck), kingpin, trailer_rear (trailer tail at rear-deck height, pointing back along
    the trailer), front / rear (ends of the STRAIGHT combination on the ground), hitch_front (tractor
    bumper, 0.55 above ground), hitch (tractor frame tail), cab_roof."""
    articulation = max(-75.0, min(75.0, float(articulation)))
    cabk = "conventional_sleeper" if sleeper else "conventional"
    t = _Truck(b, config="6x4", cab=cabk, tractor=True, steer=steer)
    tr = chassis_trailer_lowbed(length=length, well=well, axles=axles)
    kp = t.S("fifth_wheel")
    hj = b.joint("hitch", "yaw", at=kp, rot=(0, 0, articulation), parent=t.root, min=-75, max=75)
    b.add(tr, name="trailer", parent=hj)
    Mt = hj.matrix_basis
    ts = STD["TANDEM_SPACING"]
    n = max(1, int(axles))
    bog = sock(tr, "bogie")
    for i in range(n):
        b.add(axle_truck(drive=False), at=(bog.x + (i - (n - 1) / 2) * ts, 0, bog.z), name=f"trailer_axle_{i + 1}", parent=hj)
    b.add(landing_gear(extended=False), name="landing_gear", parent=hj).matrix_basis = sockets(tr)["landing"]
    # trailer dress: timber on the decks, side beams and gooseneck in the cab colour, hazard chevrons at the tail
    d0, d1, dr = sock(tr, "deck"), sock(tr, "deck_end"), sock(tr, "deck_rear")
    xt = sock(tr, "rear").x
    q = b.buf()
    for x0, x1, z in ((d1.x + 0.12, d0.x - 0.12, d0.z), (xt + 0.1, dr.x - 0.1, dr.z)):
        for y in (-0.88, -0.44, 0, 0.44, 0.88):
            q.box((x1 - x0, 0.40, 0.03), at=((x0 + x1) / 2, y, z - 0.005), origin='b', mat="timber")
    for s in (1, -1):
        q.box((d0.x - d1.x, 0.02, 0.20), at=((d0.x + d1.x) / 2, s * (HALF_W + 0.005), d0.z - 0.24), origin='b')
        q.box((dr.x - xt - 0.05, 0.03, 0.22), at=((dr.x + xt) / 2, s * (HALF_W + 0.005), dr.z - 0.23), origin='b')
        n = int((d0.x - d1.x) / 1.4)
        for i in range(n):
            q.box((0.3, 0.02, 0.07), at=(d1.x + (d0.x - d1.x) * (i + 0.5) / n, s * (HALF_W + 0.018), d0.z - 0.17), origin='b', mat="accent")
        for k in range(3):                                              # red bars on the folded ramp stubs
            q.box((0.02, 0.5, 0.11), at=(xt + 0.012, s * 0.78, dr.z + 0.06 + k * 0.19), origin='b', mat="red")
        q.box((2.5, 0.02, 0.24), at=(-1.0, s * 0.59, 0.10), origin='b')
    b.commit("dress", q, parent=hj)
    # headache rack behind the cab with beacons, oversize board on the bumper
    xb = t.cb - 0.42
    hz = ZT + 1.95
    m = b.buf()
    for s in (1, -1):
        m.beam((xb, s * 0.40, ZT), (xb, s * 0.40, hz), 0.08, mat="metal", up=(1, 0, 0))
        m.cyl(0.08, 0.14, axis='Z', at=(xb, s * 0.55, hz + 0.12), mat="accent", segs=8)
    m.box((0.05, 1.7, 0.9), at=(xb, 0, hz - 0.9), origin='b', mat="metal")
    m.box((0.08, 1.5, 0.06), at=(xb, 0, hz), origin='b', mat="dark")
    m.box((0.04, 1.9, 0.32), at=(t.mx.x + 0.03, 0, ZT - 0.52), origin='b', mat="accent")
    # chain / dunnage box on the frame against the rack, outside the swing circle of the gooseneck nose
    swing = kp.x + hypot(coll_bounds(tr)[1].x, 0.45) + 0.08
    x1 = xb - 0.06
    if x1 - swing >= 0.3:
        bl = min(0.6, x1 - swing)
        m.box((bl, 0.9, 0.45), at=(x1 - bl / 2, 0, ZT), origin='b', mat="metal")
        m.box((bl + 0.03, 0.94, 0.03), at=(x1 - bl / 2, 0, ZT + 0.45), origin='b', mat="body")
    t.commit("glue", m)
    if load:
        dz, p = bulldozer(**DOZER), (d0 + d1) / 2
        b.rig(b.add(dz, at=(p.x - 0.35, 0, p.z), name="load", parent=hj), name="cargo")
        c = b.buf()
        for sx in (1, -1):                                                  # chains over the track frames
            for sy in (1, -1):
                c.tube((p.x - 0.35 + sx * 1.5, sy * 0.95, p.z + 0.55), (p.x - 0.35 + sx * 2.35, sy * 1.2, p.z), 0.03, mat="metal", segs=4)
        b.commit("chains", c, parent=hj)
    t.socket("load", Mt @ ((d0 + d1) / 2), rot=(0, 0, articulation))
    t.socket("deck_rear", Mt @ sock(tr, "deck_rear"), rot=(0, 0, articulation))
    t.socket("kingpin", kp)
    t.socket("trailer_rear", Mt @ sock(tr, "rear"), rot=(0, 0, 180 + articulation))
    t.socket("hitch_front", (t.mx.x, 0, 0.55))
    x_tail = kp.x + coll_bounds(tr)[0].x                    # tail of the STRAIGHT combination
    t.finish(x_rear=x_tail)
