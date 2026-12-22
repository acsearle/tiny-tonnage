"""Road-truck parts that the generic part files (wheels, chassis, bodies, cabs) do not cover.

  P.Axle.Trailer     low-poly trailer / dolly axle (<= 350 tris; P.Axle.Truck(drive=False) is 820)
  P.Chassis.Dolly    frame + A-frame drawbar of a road-train converter dolly
  P.Deflector.Roof   cab-roof air deflector of a long-haul tractor
  P.Reefer.Unit      nose-mounted refrigeration unit of a rigid reefer truck body
  P.Load.Pipes       deck load: steel pipes on dunnage
  P.Load.Lumber      deck load: strapped timber packs / palletised general cargo

plus the plain helper lamp_bar() (tail-lamp bar shared by the tractor chassis dress and the dolly).
Used by mvk.assemblies.road / mvk.vehicles.road; the loads are also used on rail wagons.
"""
from mvk.core import part, STD
from mvk.parts.wheels import truck_axle_layout

FTOP = STD["FRAME_TOP"]
FW = STD["FRAME_W"]
FH = STD["FRAME_H"]
TS = STD["TANDEM_SPACING"]
AXLE_Z = STD["ROAD_AXLE_Z"]


def lamp_bar(m, x, z=-0.19, width=FW + 0.9):
    """Tail-lamp bar across a frame tail into MeshBuf m: a thin cross bar with an amber lamp cluster near each
    end.  x, z = bar centre in the buffer's coordinates (default z: 0.19 below the rail top in the truck-frame
    convention, where z=0 is the rail top)."""
    m.box((0.06, width, 0.05), at=(x, 0, z), mat="body")
    for s in (1, -1):
        m.box((0.07, 0.30, 0.12), at=(x, s * (width / 2 - 0.15), z), mat="accent")


def _spread(length, pitch, at=0.0):
    """Evenly spaced positions along a length (inset from both ends), about `pitch` apart, centred on `at`."""
    n = max(2, int(round(length / pitch)))
    return [at - length / 2 + length * (i + 0.5) / n for i in range(n)]


# ------------------------------------------------------------------------------------------------
# running gear
# ------------------------------------------------------------------------------------------------
@part("Axle.Trailer", show=[{}, dict(dual=False, w=0.385)])
def axle_trailer(b, dual=True, track=0.0, d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"]):
    """Low-poly non-driven trailer / dolly axle (the LOD of P.Axle.Truck(drive=False) for the many axles of
    semi-trailers and road trains): plain round beam, each dual pair merged into ONE tyre body with a dished
    outer rim, 12 segments like P.Wheel.Road; no drums, brake chambers or spring seats.  348 triangles
    (P.Axle.Truck(drive=False): 820, super-single 556).
    dual=False, w=0.385 is the super-single axle of European tri-axle trailers.
    ORIGIN: axle centre on the vehicle centreline; mount at z = d/2 (STD ROAD_AXLE_Z).  Axis along Y.
    Extent: x, z +-d/2; overall width = that of P.Axle.Truck with the same dual / track / w (2.50 dual,
    2.34 single, 2.435 super-single) - it fits under the same P.Mudguard.Truck.
    Params: dual; track (0 = wheels.truck_axle_layout() default: 1.88 dual pairs / 2.05 singles); d, w tyre.
    Sockets: spring_l / spring_r (top of the beam at y = +-0.41), wheel_l / wheel_r (outermost wheel
    centres), ground."""
    track, gap, overall = truck_axle_layout(dual, track, w)
    R = d / 2
    rr = d * 0.30                                   # rim radius (0.60 d, as P.Wheel.Road)
    s = R - rr
    o = gap / 2                                     # pair centre -> outer wheel centre (0 for singles)
    y_in = track / 2 - o - w / 2
    tr = 0.064 * d / STD["ROAD_TIRE_D"]
    m = b.buf()
    m.tube((0, -y_in - 0.05, 0), (0, y_in + 0.05, 0), tr, mat="body", segs=6)
    m.faces = m.faces[:-2]                          # the tube's end caps are buried in the wheels
    if dual:      # deep-dish outer wheel of a dual pair
        rim = [(0, o + .14 * w), (.34 * rr, o + .14 * w), (.50 * rr, o - .32 * w), (rr, o + .38 * w)]
    else:         # steer-style disc with a proud hub
        rim = [(0, .5 * w + .03), (.42 * rr, .20 * w), (.86 * rr, .08 * w), (rr, .38 * w)]
    tyre = [(rr, o + .38 * w), (rr + .55 * s, o + .5 * w), (R, o + .42 * w), (R, -o - .42 * w),
            (rr + .55 * s, -o - .5 * w), (0, -o - .30 * w)]
    for sy in (1, -1):
        at = (0, sy * track / 2, 0)
        rz = 0.0 if sy > 0 else 180.0
        m.lathe(rim, axis='Y', at=at, rot=(0, 0, rz), segs=12, mat="metal", caps=False)
        m.lathe(tyre, axis='Y', at=at, rot=(0, 0, rz), segs=12, mat="dark", caps=False)
    b.commit("axle", m)
    yo = track / 2 + o
    b.socket("spring_l", at=(0, 0.41, tr))
    b.socket("spring_r", at=(0, -0.41, tr))
    b.socket("wheel_l", at=(0, yo, 0))
    b.socket("wheel_r", at=(0, -yo, 0))
    b.socket("ground", at=(0, 0, -R))


@part("Chassis.Dolly", show=[{}])
def chassis_dolly(b, axles=2, drawbar=2.3):
    """Frame of a converter dolly (the little bogie that turns a semi-trailer into a full trailer in a road
    train): short twin-rail frame over the axle group, A-frame drawbar with towing eye, tail-lamp bar.
    ORIGIN (truck-frame convention): centreline, x=0 at the bogie centre = under the fifth wheel, z=0 at the
    TOP of the rails (mount at z=STD FRAME_TOP above ground).  +X = front (drawbar).
    Extent: x -(half bogie + 0.75) .. +(half bogie + 0.55 + drawbar), y +-0.43 (frame; lamp bar +-0.88),
    z -0.28 .. 0 (drawbar eye at z=-0.17 = 0.85 above ground; jockey leg down to -0.67).
    Params: axles 1..3 (length of the frame); drawbar (frame front -> towing eye).
    Sockets: fifth_wheel (origin: put a P.FifthWheel here), bogie (axle group centre at axle height), eye
    (towing eye at the drawbar tip), rear (frame tail at rail top)."""
    axles = max(1, min(3, int(axles)))
    half = TS * (axles - 1) / 2
    x0, x1 = -half - 0.75, half + 0.55
    m = b.buf()
    for s in (1, -1):
        m.box((x1 - x0, 0.08, FH), at=((x0 + x1) / 2, s * (FW / 2 - 0.04), -FH), origin='b')
    for x in (x0 + 0.05, -0.45, 0.45, x1 - 0.05):
        m.box((0.10, FW - 0.1, FH - 0.06), at=(x, 0, -FH + 0.03), origin='b')
    for i in range(axles):
        for dx in (-0.5, 0.5):
            for s in (1, -1):
                m.box((0.12, 0.07, 0.16), at=(half - i * TS + dx, s * (FW / 2 + 0.035), -FH - 0.02), mat="metal")
    ze = 0.85 - FTOP
    xe = x1 + drawbar
    for s in (1, -1):
        m.beam((x1 - 0.1, s * (FW / 2 - 0.06), -FH / 2), (xe - 0.25, s * 0.06, ze), 0.10, 0.16)
    m.box((0.10, 0.5, 0.10), at=((x1 + xe) / 2, 0, (ze - FH / 2) / 2 - 0.02), mat="body")
    m.box((0.30, 0.22, 0.14), at=(xe - 0.22, 0, ze), mat="body")
    m.lathe([(0.045, -0.03), (0.09, -0.03), (0.09, 0.03), (0.045, 0.03)], axis='Z', at=(xe, 0, ze), segs=8,
            mat="metal")
    m.box((0.06, 0.06, 0.45), at=(xe - 0.55, 0, ze - 0.50), origin='b', mat="metal")        # jockey leg
    lamp_bar(m, x0 + 0.03)
    b.commit("frame", m)
    b.socket("fifth_wheel", at=(0, 0, 0))
    b.socket("bogie", at=(0, 0, AXLE_Z - FTOP))
    b.socket("eye", at=(xe, 0, ze))
    b.socket("rear", at=(x0, 0, 0))


# ------------------------------------------------------------------------------------------------
# cab / body fittings
# ------------------------------------------------------------------------------------------------
@part("Deflector.Roof", show=[{}, dict(height=0.6)])
def deflector_roof(b, width=2.1, length=1.25, height=0.85):
    """Cab-roof air deflector (wind fairing) of a long-haul tractor pulling a box / reefer / container
    trailer: a moulded wedge rising from the roof towards the rear, with side cheeks that drop over the
    roof's edge chamfer.
    ORIGIN: centre of its REAR edge at cab-roof level (put it on the roof at the cab's rear wall); it runs
    forward to +X.
    Extent: x 0 .. length, y +-width/2, z -0.10 (cheeks) .. height.
    Params: width (2.1 suits P.Cab.Truck.Cabover), length, height (above the roof; trailer top - cab roof
    - 0.1 is about right).  Sockets: top (top of the rear edge)."""
    hw, L, H = width / 2, length, height
    m = b.buf()

    def ring(x, k, z):
        return [(x, -hw * k, -0.10), (x, hw * k, -0.10), (x, hw * k * 0.94, z), (x, -hw * k * 0.94, z)]
    m.loft([ring(0.0, 1.0, H), ring(0.06, 1.0, H), ring(L * 0.42, 0.97, H * 0.70), ring(L * 0.80, 0.90, H * 0.28),
            ring(L, 0.80, 0.02)])
    # recessed dark back panel: reads as the hollow rear of the moulding
    m.box((0.02, width * 0.84, H - 0.16), at=(-0.01, 0, 0.06), origin='b', mat="dark")
    b.commit("deflector", m)
    b.socket("top", at=(0, 0, H))


@part("Reefer.Unit", show=[{}])
def reefer_unit(b, width=1.8, height=1.0, depth=0.42):
    """Nose-mounted truck refrigeration unit (Thermo King / Carrier style) for the front wall of a RIGID
    reefer body, where it sits above the cab roof: housing with tapered top, dark condenser grille, roof fan.
    (Semi-trailers use P.Body.Box(reefer=True), whose bigger unit hangs lower.)
    ORIGIN: centre of the TOP edge of its mounting face (the face bolted to the box front wall); the unit
    hangs down from there and projects to +X.
    Extent: x 0 .. depth (+0.02 grille), y +-width/2, z -height .. +0.03 (fan).
    Params: width, height, depth.  Sockets: none."""
    m = b.buf()
    m.box((depth, width, height), at=(depth / 2, 0, -height), origin='b', taper=(1.0, 0.94))
    m.box((0.03, width - 0.3, height * 0.45), at=(depth + 0.005, 0, -height * 0.6), origin='b', mat="dark")
    m.cyl(min(0.26, depth * 0.45), 0.04, axis='Z', at=(depth / 2, min(0.4, width / 4), 0.01), segs=10, mat="dark")
    b.commit("unit", m)


# ------------------------------------------------------------------------------------------------
# deck loads
# ------------------------------------------------------------------------------------------------
@part("Load.Pipes", show=[{}, dict(length=6.0, d=0.9, rows=2)])
def load_pipes(b, length=12.0, width=2.4, d=0.6, rows=2):
    """Deck load: steel pipes stacked in a pyramid on timber dunnage with chocks and lashing straps.
    ORIGIN: centre of the footprint, z=0 on the deck.  Extent: x +-length/2, y +-(n * d / 2 + 0.02) where
    n = int(width / d) pipes in the bottom row (2.44 wide by default: inside STD ROAD_W), z 0 ..
    0.1 + d * (1 + 0.87 * (rows - 1)).
    Params: length (pipe length); width (available deck width: the bottom row holds int(width / d) pipes);
    d (pipe diameter); rows (layers, each one pipe fewer than the one below).  Sockets: top."""
    n0 = max(1, int((width + 1e-6) / d))
    rows = max(1, min(int(rows), n0))
    r = d / 2
    m = b.buf()
    z0 = 0.10
    for x in _spread(length, 3.0):
        m.box((0.12, n0 * d, z0), at=(x, 0, 0), origin='b', mat="cargo")
        for s in (1, -1):      # chocks tucked under the curve of the outer pipes (inside the footprint)
            m.box((0.12, 0.14, 0.16), at=(x, s * (n0 * r - 0.07), z0), origin='b', mat="cargo", taper=(1, 0.3))
    top = z0
    for k in range(rows):
        n = n0 - k
        z = z0 + r + k * d * 0.866
        for i in range(n):
            y = (i - (n - 1) / 2) * d
            # open tube wall + dark discs just inside each end (reads as a hollow pipe, cheap)
            m.lathe([(r * 0.86, -length / 2), (r, -length / 2), (r, length / 2), (r * 0.86, length / 2)], axis='X',
                    at=(0, y, z), segs=8, mat="metal", caps=False)
            for sx in (1, -1):
                m.lathe([(r * 0.87, 0.0), (0.0, 0.0)], axis='X', at=(sx * (length / 2 - 0.04), y, z), segs=8,
                        mat="dark", caps=False)
        top = z + r
    for x in _spread(length, 2.4):                      # lashing straps over the stack
        hw = n0 * r + 0.005
        ht = (n0 - rows + 1) * r
        m.pipe([(x, -hw, 0.0), (x, -hw, z0 + r), (x, -ht, top + 0.01), (x, ht, top + 0.01), (x, hw, z0 + r),
                (x, hw, 0.0)], 0.015, mat="accent", segs=4)
    b.commit("pipes", m)
    b.socket("top", at=(0, 0, top))


@part("Load.Lumber", show=[{}, dict(length=6.0, tiers=2)])
def load_lumber(b, length=12.0, width=2.4, tiers=3, pack_l=4.0):
    """Deck load: strapped packs of sawn timber (reads equally as boxed / palletised general cargo), two
    abreast, stacked in tiers on dunnage bearers; the top tier is left incomplete.
    ORIGIN: centre of the footprint, z=0 on the deck.  Extent: x +-length/2, y +-width/2, z 0 .. tiers * 0.62.
    Params: length (deck length to fill), width, tiers (1..4), pack_l (nominal pack length; each row is filled
    with equal packs of about this length).  Sockets: top."""
    tiers = max(1, min(4, int(tiers)))
    n = max(1, int(round(length / pack_l)))
    pl = length / n - 0.10
    pw = width / 2 - 0.04
    ph, pitch = 0.52, 0.62
    m = b.buf()
    for t in range(tiers):
        z = t * pitch + 0.10
        for i in range(n):
            x = -length / 2 + (i + 0.5) * length / n
            for s in (1, -1):
                if t == tiers - 1 and tiers > 1 and n > 1 and (i == n - 1 or (i == 0 and s < 0 and n > 2)):
                    continue                                     # gaps in the top tier: reads as cargo
                y = s * (pw / 2 + 0.02)
                m.box((pl, pw, ph), at=(x, y, z), origin='b', mat="cargo")
                for dx in _spread(pl, 2.0, at=x):
                    m.box((0.05, pw + 0.016, ph + 0.016), at=(dx, y, z - 0.008), origin='b', mat="dark")
            for dx in _spread(pl, 2.0, at=x):                    # dunnage bearers under the pair of packs
                m.box((0.09, width - 0.2, 0.10), at=(dx, 0, z - 0.10), origin='b', mat="cargo")
    b.commit("packs", m)
    b.socket("top", at=(0, 0, tiers * pitch))
