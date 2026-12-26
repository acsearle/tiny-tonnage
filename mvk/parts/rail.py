"""Rail running gear: wheelset, bogie frames, knuckle coupler, track panels, crane-rail wheel.

All rail items use standard gauge (STD['GAUGE']) and treat TOP OF RAIL as z=0 unless stated."""
from mvk.core import part, STD

G = STD["GAUGE"]
JOURNAL_Y = 0.98          # axle-box / side-frame centre line (y = +-0.98)
RAIL_HEAD = 0.07          # rail head width
RAIL_CL = G / 2 + RAIL_HEAD / 2   # rail centre line y


# ----------------------------------------------------------------------------------------------
LOCO_WHEEL_D = 1.07       # diesel-electric loco wheel (42 in); wagons use STD['RAIL_WHEEL_D'] = 0.92


@part("Wheelset.Rail", show=[{}])
def wheelset_rail(b, diameter=STD["RAIL_WHEEL_D"], boxes=True):
    """Standard-gauge rail wheelset: two flanged wheels pressed on an axle, with outboard axle boxes.
    ORIGIN: axle centre on the track centreline, axis along Y (mount at z = diameter/2 above rail;
    STD['RAIL_AXLE_Z'] for the default 0.92 m wheel).
    Extent: x,z +-(diameter/2 + 0.028 flange); y +-1.09 (axle boxes at y = +-0.98, 0.26 x 0.22 x 0.26).
    Parameters: diameter (tread dia, 0.92 freight / 1.07 loco), boxes (axle boxes on/off).
    Sockets: box_l, box_r (top centre of each axle box, where a pedestal / spring sits).
    About 310 triangles."""
    r = diameter / 2
    m = b.buf()
    yb = G / 2 - 0.0375           # back of flange (back-to-back 1.36)
    prof = [(0.09, 0.0), (r + 0.028, 0.0), (r, 0.04), (r - 0.004, 0.135), (0.16, 0.115), (0.09, 0.17)]
    m.lathe(prof, axis='Y', at=(0, yb, 0), mat="metal", segs=12)
    if boxes:
        m.box((0.26, 0.22, 0.26), at=(0, JOURNAL_Y, 0), mat="dark")
    m.mirrored('Y')
    m.cyl(0.085, 2 * JOURNAL_Y - 0.2, axis='Y', mat="metal", segs=6)
    b.commit("wheelset", m)
    b.socket("box_l", at=(0, JOURNAL_Y, 0.13))
    b.socket("box_r", at=(0, -JOURNAL_Y, 0.13))


# ----------------------------------------------------------------------------------------------
def _axle_xs(axles, wheelbase):
    return [(i - (axles - 1) / 2) * wheelbase for i in range(axles)]


def _frame_freight(b, m, wb):
    """Three-piece truck: two cast side frames + sprung bolster.  Returns pivot z."""
    h = wb / 2
    ys, th = JOURNAL_Y, 0.16
    top = [(-h - 0.30, 0.61), (-h + 0.22, 0.61), (-0.42, 0.70), (0.42, 0.70), (h - 0.22, 0.61), (h + 0.30, 0.61),
           (h + 0.30, 0.71), (h - 0.10, 0.73), (0.48, 0.82), (-0.48, 0.82), (-h + 0.10, 0.73), (-h - 0.30, 0.71)]
    m.extrude(top, th, plane='XZ', at=(0, ys, 0))
    for sx in (-1, 1):
        # pedestal jaws either side of the axle box
        for dx in (-0.19, 0.19):
            m.box((0.09, th, 0.29), at=(sx * h + dx, ys, 0.34), origin='b')
        # tension (bottom) member sloping to the spring seat, and the bolster column
        m.beam((sx * (h - 0.19), ys, 0.42), (sx * 0.46, ys, 0.19), th, 0.12, up=(0, 0, 1))
        m.box((0.10, th, 0.56), at=(sx * 0.41, ys, 0.15), origin='b')
        # brake shoe on the inner tread of each wheel
        m.box((0.07, 0.11, 0.30), at=(sx * (h - 0.50), G / 2 + 0.05, 0.44), mat="dark")
    m.box((1.0, th, 0.10), at=(0, ys, 0.14), origin='b')          # spring plank seat
    for x in (-0.13, 0.13):                                       # coil springs in the nest
        m.cyl(0.11, 0.24, axis='Z', at=(x, ys + 0.01, 0.32), mat="metal", segs=6)
    m.mirrored('Y')
    # bolster (fish-bellied casting across the truck), centre bowl, side bearings, brake beams
    bol = [(-1.08, 0.44), (-0.50, 0.36), (0.50, 0.36), (1.08, 0.44), (1.08, 0.66), (0.30, 0.70), (-0.30, 0.70),
           (-1.08, 0.66)]
    m.extrude(bol, 0.44, plane='YZ')
    m.cyl(0.20, 0.04, axis='Z', at=(0, 0, 0.72), mat="metal", segs=10)
    for sx in (-1, 1):
        m.beam((sx * (h - 0.56), -0.80, 0.44), (sx * (h - 0.56), 0.80, 0.44), 0.07, 0.10, mat="dark")
    b.socket("side_bearing_l", at=(0, 0.63, 0.74))
    b.socket("side_bearing_r", at=(0, -0.63, 0.74))
    return 0.74


def _frame_rigid(b, m, xs, wb, heavy, wd):
    """Rigid fabricated bogie frame: deep drop-belly side frames arched over the axle boxes, horn guides, primary
    coils, equalizer bars, tread brake blocks on hangers; heavy=True adds nose-hung traction motors and sand
    boxes.  Returns pivot z."""
    za = wd / 2
    ys, th = JOURNAL_Y, 0.20
    Lh = xs[-1] + 0.64
    z1 = wd + 0.09                      # frame top (clears the wheel flange tops by 6 cm)
    zar, zbel, zend = za + 0.30, za + 0.04, za + 0.14
    n = len(xs)
    side = [(-Lh, zend + 0.08), (-Lh + 0.10, zend)]
    for i, x in enumerate(xs):
        side += [(x - 0.44, zend if i == 0 else zbel), (x - 0.30, zar), (x + 0.30, zar),
                 (x + 0.44, zend if i == n - 1 else zbel)]
    side += [(Lh - 0.10, zend), (Lh, zend + 0.08), (Lh, z1 - 0.10), (Lh - 0.25, z1), (-Lh + 0.25, z1),
             (-Lh, z1 - 0.10)]
    m.extrude(side, th, plane='XZ', at=(0, ys, 0))
    for x in xs:
        for dx in (-0.22, 0.22):
            m.box((0.14, th, zar - za + 0.22), at=(x + dx, ys, za - 0.20), origin='b')    # horn guides
        m.box((0.60, 0.10, 0.05), at=(x, ys, za - 0.24), origin='b', mat="dark")         # pedestal tie bar
        m.cyl(0.10, zar - za - 0.12, axis='Z', at=(x, ys + 0.01, (zar + za + 0.12) / 2), mat="metal", segs=6)
        m.beam((x + 0.12, ys + 0.13, za + 0.04), (x + 0.36, ys + 0.13, zar + 0.14), 0.06, mat="dark")   # damper
        for s in (-1, 1):                                                                # tread brake blocks
            xb = x + s * (za + 0.06)
            m.box((0.10, 0.20, 0.34), at=(xb, G / 2 + 0.08, za + 0.02), mat="dark")      # (reach the side frame)
    for xa, xb in zip(xs[:-1], xs[1:]):
        xm = (xa + xb) / 2
        m.box((xb - xa - 0.58, 0.08, 0.12), at=(xm, ys + 0.06, za - 0.10), mat="dark")   # equalizer bar
        m.cyl(0.08, 0.42, axis='X', at=(xm, ys + 0.16, z1 - 0.16), mat="dark", segs=6)   # brake cylinder
    for sx in (-1, 1):                                                                   # secondary rubber pads
        m.cyl(0.17, 0.08, axis='Z', at=(sx * min(0.55, wb * 0.3), ys - 0.02, z1 + 0.04), mat="dark", segs=6)
    if heavy:                                                                            # sand boxes on the ends
        for sx in (-1, 1):
            m.box((0.22, 0.14, 0.40), at=(sx * (Lh - 0.13), ys + 0.16, za + 0.02), origin='b')
    m.mirrored('Y')
    yi = ys - th / 2 + 0.01
    zt0 = za + 0.32                                                                      # clears the motors
    for sx in (-1, 1):                                                                   # end transoms
        m.box((0.14, 2 * yi, 0.22), at=(sx * (Lh - 0.07), 0, z1 - 0.24), origin='b')
    if n > 2:
        for xa, xb in zip(xs[:-1], xs[1:]):                                              # cross transoms
            m.box((0.30, 2 * yi, z1 - 0.02 - zt0), at=((xa + xb) / 2, 0, zt0), origin='b')
        # centre bolster: over the middle wheelset -> deep part only between the wheels, thin plate across
        m.box((0.70, 1.24, z1 - 0.04 - zt0), at=(0, 0, zt0), origin='b')
        m.box((0.70, 2 * yi, 0.05), at=(0, 0, z1 - 0.05), origin='b')
    else:
        m.box((0.70, 2 * yi, z1 - zt0), at=(0, 0, zt0), origin='b')
    # traction motors: nose-suspended, each hangs towards the bogie centre (middle one towards -X)
    for x in (xs if heavy else []):
        d = -1 if x > -1e-6 else 1
        m.cyl(0.29, 0.86, axis='Y', at=(x + d * 0.42, 0, za), mat="dark", segs=10)
        m.box((0.44, 0.30, 0.50), at=(x + d * 0.15, -0.5, za), mat="dark")               # gear case
    m.cyl(0.28, 0.05, axis='Z', at=(0, 0, z1 + 0.025), mat="metal", segs=10)             # centre bowl
    for sy in (-1, 1):
        b.socket("side_bearing_l" if sy > 0 else "side_bearing_r",
                 at=(0, sy * (ys - 0.02), z1 + 0.08))
    return z1 + 0.05


@part("Bogie.Frame.Rail", show=[{}, dict(loco=True, wheelbase=2.7), dict(axles=3, loco=True, wheelbase=2.0)])
def bogie_frame_rail(b, axles=2, wheelbase=STD["BOGIE_WHEELBASE"], loco=False, wheel_d=None):
    """Rail bogie (truck) frame WITHOUT wheelsets.  Three styles:
    * FREIGHT (axles=2, loco=False): three-piece truck - two cast side frames with pedestal jaws, coil spring
      nests and a fish-bellied bolster with centre bowl, side bearings, brake beams.  Always 0.92 m wheels.
    * LOCO (loco=True, 2 or 3 axles): rigid fabricated frame with deep drop-belly side frames arched over the
      axle boxes, horn guides, primary coils, equalizer bars, tread brake blocks, dampers, brake cylinders,
      nose-hung traction motors, sand boxes, centre bolster.  Wheels default to 1.07 m.
    * RIGID UNPOWERED (axles=3, loco=False): the loco-style frame without motors / sand boxes on 0.92 m wheels
      (heavy-duty wagon, tender, slag / torpedo car bogie).
    ORIGIN: bogie centre at TOP OF RAIL (z=0), running along X.
    Extent: x +-(wheelbase*(axles-1)/2 + 0.30 freight | 0.64 loco/rigid); y +-1.08 freight, +-1.22 loco/rigid;
    top z 0.82 freight, wheel_d + 0.18 loco/rigid (1.25 loco).
    Parameters: axles 2|3; wheelbase = spacing between ADJACENT axles (1.8 freight, 2.0-2.7 loco; loco style
    needs >= 1.7, rigid unpowered >= wheel_d + 0.25, else ValueError); loco; wheel_d = wheel tread diameter the
    frame is built around (None: 1.07 if loco else 0.92; the freight style only accepts 0.92).
    Sockets: pivot (centre bearing on top of the bolster: z = 0.74 freight, z = wheel_d + 0.14 loco/rigid =
    1.21 loco, 1.06 rigid on 0.92 wheels), side_bearing_l / side_bearing_r, axle_0..axle_{n-1} (axle centres,
    rear to front, z = wheel_d / 2)."""
    if axles not in (2, 3):
        raise ValueError("P.Bogie.Frame.Rail: axles must be 2 or 3")
    freight = axles == 2 and not loco
    if wheel_d is None:
        wheel_d = LOCO_WHEEL_D if loco else STD["RAIL_WHEEL_D"]
    xs = _axle_xs(axles, wheelbase)
    m = b.buf()
    if freight:
        if abs(wheel_d - STD["RAIL_WHEEL_D"]) > 1e-6:
            raise ValueError("P.Bogie.Frame.Rail: the freight three-piece frame only takes 0.92 m wheels")
        if wheelbase < 1.5:
            raise ValueError("P.Bogie.Frame.Rail: freight wheelbase must be >= 1.5")
        zp = _frame_freight(b, m, wheelbase)
    else:
        wmin = 1.7 if loco else wheel_d + 0.25
        if wheelbase < wmin - 1e-9:
            raise ValueError(f"P.Bogie.Frame.Rail: wheelbase must be >= {wmin:g} for this style")
        zp = _frame_rigid(b, m, xs, wheelbase, loco, wheel_d)
    b.commit("frame", m)
    b.socket("pivot", at=(0, 0, zp))
    for i, x in enumerate(xs):
        b.socket(f"axle_{i}", at=(x, 0, wheel_d / 2))


# ----------------------------------------------------------------------------------------------
@part("Coupler.Rail")
def coupler_rail(b):
    """AAR / Janney knuckle coupler with shank, striker casting and draft-gear stub.
    ORIGIN: centre of the pulling face, coupler pointing +X (mount at z = STD['COUPLER_Z'] above rail; the vehicle
    end sill should be near x = -0.55).  Two couplers facing each other at the same point interlock.
    Extent: x -0.95..+0.10, y +-0.30, z +-0.19.
    Sockets: mount (rear of the draft-gear stub, x = -0.95), striker (face of the striker plate, x = -0.55)."""
    m = b.buf()
    # head in plan: knuckle on the -Y side reaches past the pulling face, guard arm on +Y is recessed
    head = [(-0.34, -0.11), (-0.20, -0.21), (-0.02, -0.21), (0.08, -0.17), (0.10, -0.08), (0.06, -0.01),
            (-0.02, 0.0), (-0.10, 0.03), (-0.10, 0.13), (-0.02, 0.17), (-0.03, 0.22), (-0.16, 0.21), (-0.34, 0.11)]
    m.extrude(head, 0.28, plane='XY', mat="metal")
    m.cyl(0.035, 0.34, axis='Z', at=(0.01, -0.10, 0), mat="dark", segs=6)        # knuckle pin
    m.box((0.36, 0.15, 0.13), at=(-0.50, 0, 0), mat="metal")                     # shank
    m.box((0.08, 0.60, 0.38), at=(-0.59, 0, 0.0))                                # striker plate
    m.box((0.36, 0.42, 0.30), at=(-0.77, 0, 0), taper=(1.0, 1.0), mat="dark")    # draft gear pocket
    m.box((0.10, 0.08, 0.05), at=(-0.25, 0.16, 0.16), mat="dark")                # uncoupling lever lug
    b.commit("coupler", m)
    b.socket("mount", at=(-0.95, 0, 0))
    b.socket("striker", at=(-0.55, 0, 0))


# ----------------------------------------------------------------------------------------------
def _rail_profile(z0, z1, head=RAIL_HEAD, foot=0.14):
    hh = (z1 - z0)
    return [(-foot / 2, z0), (foot / 2, z0), (foot / 2, z0 + 0.14 * hh), (0.012, z0 + 0.28 * hh),
            (0.012, z0 + 0.68 * hh), (head / 2, z0 + 0.74 * hh), (head / 2, z1), (-head / 2, z1),
            (-head / 2, z0 + 0.74 * hh), (-0.012, z0 + 0.68 * hh), (-0.012, z0 + 0.28 * hh),
            (-foot / 2, z0 + 0.14 * hh)]


@part("Track.Rail", show=[{}, dict(length=6, ballast=False), dict(length=1.2)])
def track_rail(b, length=12.0, sleepers=True, ballast=True):
    """Straight standard-gauge track panel: two flat-bottom rails on sleepers (0.6 m spacing) over a low ballast
    bed.  Panels butt end to end (sleeper pattern is continuous across joints).
    ORIGIN: centre of the panel on the GROUND (z=0), running along X.  TOP OF RAIL is exactly
    z = STD['RAIL_TOP'] (0.18) - place rail vehicles at that height.
    Extent: x +-length/2; y +-1.30 sleepers (+-1.75 with ballast); z 0..0.18.
    Parameters: length; sleepers (False = bare rails, e.g. embedded / on a deck); ballast (shoulder bed).
    Sockets: top (0,0,RAIL_TOP), end_front, end_rear (panel ends at top of rail)."""
    zt = STD["RAIL_TOP"]
    zs = 0.055 if sleepers else 0.0
    m = b.buf()
    if ballast and sleepers:
        m.extrude([(-1.75, 0.0), (1.75, 0.0), (1.50, 0.03), (-1.50, 0.03)], length, plane='YZ', mat="cargo")
    if sleepers:
        n = max(1, int(round(length / 0.6)))
        p = length / n
        for i in range(n):
            m.box((0.24, 2.6, zs - 0.012), at=(-length / 2 + (i + 0.5) * p, 0, 0.012), origin='b', mat="dark")
    for sy in (-1, 1):
        m.extrude(_rail_profile(zs, zt), length, plane='YZ', at=(0, sy * RAIL_CL, 0), mat="metal")
    b.commit("track", m)
    b.socket("top", at=(0, 0, zt))
    b.socket("end_front", at=(length / 2, 0, zt))
    b.socket("end_rear", at=(-length / 2, 0, zt), rot=(0, 0, 180))


@part("Track.CraneRail", show=[dict(length=12, gauge=8.0)])
def track_cranerail(b, length=12.0, gauge=0.0):
    """Flush crane rail: heavy crane-rail head in a slot between two concrete strips (quay / stockyard runway).
    gauge=0 gives ONE rail on the centreline; gauge>0 gives two rails at y = +-gauge/2 (stacker-reclaimer 6-10 m,
    ship-to-shore crane 15-30 m), each in its own 0.90 m wide concrete strip.
    ORIGIN: centre of the panel on the GROUND (z=0), running along X.  Rail head top at z = 0.02, concrete top
    z = 0.010, slot floor z = 0.004, clip plates z = 0.015 (inside the slot).
    Extent: x +-length/2; y +-(gauge/2 + 0.45); z 0..0.02.
    Sockets: top (0,0,0.02); rail_l / rail_r (rail head centres; both on the centreline when gauge=0);
    end_front, end_rear (panel ends on the centreline at z = 0.02)."""
    m = b.buf()
    ys = [0.0] if gauge <= 0 else [-gauge / 2, gauge / 2]
    n = max(1, int(round(length / 1.5)))
    for y in ys:
        for s in (-1, 1):
            m.box((length, 0.30, 0.010), at=(0, y + s * 0.30, 0), origin='b', mat="cargo")   # concrete strips
            for i in range(n):                                                               # clip plates
                m.box((0.16, 0.08, 0.015), at=(-length / 2 + (i + 0.5) * length / n, y + s * 0.095, 0), origin='b',
                      mat="metal")
        m.box((length, 0.30, 0.004), at=(0, y, 0), origin='b', mat="dark")          # slot floor / sole plate
        m.box((length, 0.10, 0.020), at=(0, y, 0), origin='b', mat="metal")         # rail head
    b.commit("track", m)
    b.socket("top", at=(0, 0, 0.02))
    b.socket("rail_l", at=(0, ys[-1], 0.02))
    b.socket("rail_r", at=(0, ys[0], 0.02))
    b.socket("end_front", at=(length / 2, 0, 0.02))
    b.socket("end_rear", at=(-length / 2, 0, 0.02), rot=(0, 0, 180))


# ----------------------------------------------------------------------------------------------
CRANE_BOX_TOP = 0.40      # top of the P.Wheel.CraneRail wheel box above the wheel axle


@part("Wheel.CraneRail", show=[{}, dict(motor=True)])
def wheel_cranerail(b, motor=False, side=1):
    """Double-flanged steel crane travel wheel (STD['CRANE_WHEEL_D'] = 0.63 m tread) in a wheel box: two side
    plates, bearing housings, top plate; optional travel drive (gearbox + motor).
    ORIGIN: wheel axle centre, axis along Y, rolling along X (rail top is at z = -0.315).
    Extent: x +-0.46, y +-0.23 (to side*0.95 with motor), z -0.355..+0.40.
    Parameters: motor (travel drive on/off); side = +1 | -1: which side (+Y / -Y) the drive sticks out on
    (use side=-1 for the opposite rail rather than a negative instance scale).
    Sockets: top (centre of the top plate, z = +0.40), rail (contact point on the rail, z = -0.315).
    About 210 triangles (250 with motor)."""
    r = STD["CRANE_WHEEL_D"] / 2
    s = -1 if side < 0 else 1
    m = b.buf()
    prof = [(0.07, -0.085), (r + 0.04, -0.085), (r, -0.05), (r, 0.05), (r + 0.04, 0.085), (0.07, 0.085)]
    m.lathe(prof, axis='Y', mat="metal", segs=10)
    zt = CRANE_BOX_TOP
    plate = [(-0.46, zt), (-0.46, 0.10), (-0.30, -0.14), (0.30, -0.14), (0.46, 0.10), (0.46, zt)]
    for sy in (-1, 1):
        m.extrude(plate, 0.035, plane='XZ', at=(0, sy * 0.125, 0))
        m.cyl(0.14, 0.09, axis='Y', at=(0, sy * 0.185, 0), mat="dark", segs=6)
    m.box((0.92, 0.285, 0.04), at=(0, 0, zt - 0.04), origin='b')
    if motor:
        m.box((0.42, 0.24, 0.50), at=(0.05, s * 0.35, 0.03))                      # gearbox
        m.cyl(0.14, 0.50, axis='Y', at=(0.12, s * 0.70, 0.16), segs=8)            # motor
    b.commit("wheel", m)
    b.socket("top", at=(0, 0, zt))
    b.socket("rail", at=(0, 0, -r))
