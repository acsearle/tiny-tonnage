"""Light vehicles and modular transporters: V.Van, V.Pickup, V.Ute.Service, V.SPMT."""
from mvk.core import vehicle, STD, sock, dims, coll_bounds, local_matrix
from mvk.parts.light import cab_light, body_van_rear, body_pickup_bed, body_light_tray
from mvk.parts.wheels import axle_light, wheel_road
from mvk.parts.chassis import powerpack_spmt
from mvk.assemblies.spmt import spmt_module
from mvk.parts.special import (load_vessel, load_transformer, load_bridge_beam, load_module, cab_light_pickup,
                               cab_light_van)

TYRE_4X4 = (0.80, 0.26)       # all-terrain tyre (265/70R17) of the pickup / ute: diameter, width
RIDE_4X4 = 0.08               # body lift of the 4x4s over the P.Cab.Light design height


def _at(inst, name):
    """Position of socket `name` of instance `inst` in the item being built."""
    return (local_matrix(inst) @ sock(inst.instance_collection, name).to_4d()).to_3d()


def _light_rolling(b, cab, rear, ride=0.0, tyre=None, front_extra=0.0, steer=0.0, dual=False):
    """Cab + rear body + both axles, centred in x on the origin (front_extra = length of anything that
    will be added ahead of the cab's bumper, e.g. a bull bar).  The body is lifted by `ride`; the axles
    take their x from the 'axle_front' / 'axle_rear' sockets and stand on the ground (z = tyre radius).
    Returns (cab inst, rear inst, x offset)."""
    d, w = tyre or (STD["LIGHT_TIRE_D"], STD["LIGHT_TIRE_W"])
    front = coll_bounds(cab)[1].x + front_extra
    tail = sock(cab, "back").x + coll_bounds(rear)[0].x
    xo = -(front + tail) / 2
    c = b.add(cab, at=(xo, 0, ride), name="cab")
    r = b.attach(rear, to=c, socket="back", name="rear")
    b.add(axle_light(drive=False, steer=True, steer_angle=steer, d=d, w=w), at=(_at(c, "axle_front").x, 0, d / 2),
          name="axle_front")
    b.add(axle_light(dual=dual, d=d, w=w), at=(_at(r, "axle_rear").x, 0, d / 2), name="axle_rear")
    return c, r, xo


def _bullbar(m, x, z=0.0, hw=0.80):
    """Tubular bull bar ahead of the bumper at x (z = body lift)."""
    xb = x + 0.10
    m.tube((xb, -hw - 0.1, z + 0.56), (xb, hw + 0.1, z + 0.56), 0.045, mat="dark", segs=6)
    m.pipe([(xb, -0.42, z + 0.50), (xb, -0.42, z + 1.12), (xb, 0.42, z + 1.12), (xb, 0.42, z + 0.50)], 0.04, mat="dark",
           segs=6)
    for s in (1, -1):
        m.pipe([(xb, s * 0.42, z + 1.02), (xb - 0.02, s * hw, z + 0.98), (xb - 0.06, s * (hw + 0.1), z + 0.60)], 0.035,
               mat="dark", segs=6)
        m.box((0.18, 0.08, 0.10), at=(xb - 0.09, s * 0.42, z + 0.56), mat="dark")


def _hitch(b, m, x, z=0.0):
    m.box((0.22, 0.09, 0.09), at=(x - 0.05, 0, z + 0.42), mat="dark")
    m.cyl(0.035, 0.09, axis='Z', at=(x - 0.14, 0, z + 0.50), mat="metal", segs=6)
    b.socket("hitch", at=(x - 0.14, 0, z + 0.50))


# ----------------------------------------------------------------------------------------------
@vehicle("Van", show=[{}, dict(high_roof=True, length=3.6, roof_rack=True)])
def van(b, length=3.0, high_roof=False, roof_rack=False, steer=0.0):
    """Panel van (Sprinter / Transit / Crafter class): P.Cab.Light.Van (the tall-roof van variety of
    P.Cab.Light) + P.Body.Van.Rear on two P.Axle.Light.  Default = medium wheelbase, medium roof:
    5.9 L x 2.0 W (2.28 over mirrors) x 2.35 H, wheelbase 3.7; high_roof=True, length=3.6 = long
    high-roof van 6.5 x 2.0 x 2.65.
    ORIGIN: on the ground at the centre of the vehicle (x: bumper to bumper).
    Params: length = load-body length behind the cab (2.4 - 4.2); high_roof; roof_rack (tradesman's
    ladder rack with a ladder and a conduit tube on the roof); steer (front wheels, degrees, + left).
    Sockets: hitch (tow ball), roof (centre of the body roof), load (floor centre of the load space),
    door_rear (rear door sill on the centreline), cab_roof."""
    cab = cab_light_van()
    rear = body_van_rear(length=length, high_roof=high_roof)
    c, r, xo = _light_rolling(b, cab, rear, steer=steer)
    roof = _at(r, "roof")
    back = _at(r, "back")
    m = b.buf()
    _hitch(b, m, back.x)
    if roof_rack:
        zr = roof.z
        x0, x1 = back.x + 0.25, back.x + length - 0.15
        n = max(2, int(round((x1 - x0) / 1.1)))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            m.box((0.05, 1.50, 0.04), at=(x, 0, zr + 0.14), mat="metal")
            for s in (1, -1):
                m.box((0.05, 0.04, 0.16), at=(x, s * 0.73, zr + 0.06), mat="metal")
        # ladder (two stiles + rungs) and a conduit tube
        for y in (0.15, 0.55):
            m.box((x1 - x0 + 0.5, 0.05, 0.07), at=((x0 + x1) / 2 + 0.05, y, zr + 0.20), mat="accent")
        nr = int((x1 - x0 + 0.4) / 0.4)
        for i in range(nr + 1):
            m.box((0.04, 0.40, 0.03), at=(x0 - 0.15 + i * 0.4, 0.35, zr + 0.20), mat="accent")
        m.cyl(0.09, x1 - x0 + 0.2, axis='X', at=((x0 + x1) / 2, -0.45, zr + 0.26), mat="dark", segs=8)
    b.commit("glue", m)
    floor = _at(c, "floor").z + 0.20
    b.socket("roof", at=roof)
    b.socket("cab_roof", at=_at(c, "roof"))
    b.socket("load", at=(back.x + length / 2, 0, floor))
    b.socket("door_rear", at=(back.x, 0, floor))


@vehicle("Pickup", show=[{}, dict(crew=False, bed=2.3, sports_bar=False, bullbar=True)])
def pickup(b, crew=True, bed=1.5, sports_bar=True, bullbar=False, ride=RIDE_4X4, steer=0.0):
    """Pickup truck (Hilux / Ranger / D-Max class 4x4): P.Cab.Light.Pickup (the low-roof pickup variety
    of P.Cab.Light) + P.Body.Pickup.Bed on two P.Axle.Light with 0.80 m all-terrain tyres, the body
    lifted 0.08 m (belt line / bed rail 1.30, bonnet 1.20, roof 1.83).
    Default = double cab, short bed: 5.3 L x 2.0 W (2.28 over mirrors) x 1.83 H, wheelbase 3.0;
    crew=False, bed=2.3 = single-cab long bed (5.4 m with the bull bar, wheelbase 3.15).
    ORIGIN: on the ground at the centre of the vehicle.
    Params: crew (four-door cab), bed (bed length 1.2 - 2.4), sports_bar (tubular hoop behind the cab),
    bullbar, ride (body lift over the cab's design height, 0 - 0.15), steer (front wheels, degrees).
    Sockets: hitch, bed (centre of the bed floor), roof."""
    ride = max(0.0, min(0.15, ride))
    cab = cab_light_pickup(crew=crew)
    rear = body_pickup_bed(length=bed)
    c, r, xo = _light_rolling(b, cab, rear, ride=ride, tyre=TYRE_4X4, front_extra=0.16 if bullbar else 0.0,
                              steer=steer)
    back = _at(r, "back")
    bedp = _at(r, "bed")
    xf = _at(c, "back").x
    zr = ride + dims(rear).z + coll_bounds(rear)[0].z          # bed rail
    zt = _at(c, "roof").z
    m = b.buf()
    _hitch(b, m, back.x - 0.10, ride)
    if sports_bar:
        top = zt - 0.10
        m.pipe([(xf - 0.12, -0.86, zr), (xf - 0.14, -0.80, top), (xf - 0.14, 0.80, top), (xf - 0.12, 0.86, zr)], 0.04,
               mat="dark", segs=6)
        for s in (1, -1):
            m.tube((xf - 0.55, s * 0.86, zr), (xf - 0.15, s * 0.81, top - 0.08), 0.04, mat="dark", segs=6)
    if bullbar:
        _bullbar(m, xo + coll_bounds(cab)[1].x - 0.06, ride)
    b.commit("glue", m)
    b.socket("bed", at=bedp)
    b.socket("roof", at=_at(c, "roof"))


@vehicle("Ute.Service", show=[{}, dict(crew=True, tray=2.0, pod='toolboxes')])
def ute_service(b, crew=False, tray=2.4, pod='service', flag=True, ride=RIDE_4X4, steer=0.0):
    """Mine-site service ute (LandCruiser 79 class light vehicle in mine spec): P.Cab.Light (tall upright
    glasshouse) + flat P.Body.Light.Tray on P.Axle.Light with 0.80 m all-terrain tyres, the body lifted
    0.08 m, dressed with the site kit: bull bar, amber beacon on the roof, buggy-whip flag pole on a
    bull-bar bracket (top 4.5 m above ground), high-visibility stripe along the doors and tray sides,
    call-sign plates on the doors, cross toolbox behind the headboard, and on the tray either a service
    pod (diesel / lube tank with hose reel) plus a spare wheel, or a pair of side toolboxes.
    ORIGIN: on the ground at the centre of the vehicle (bull bar to tail).
    Overall: 5.5 L (single cab, 2.4 tray) x 2.0 W (2.28 mirrors) x 2.01 H to the roof (beacon 2.2,
    flag 4.5); wheelbase 3.15.
    Params: crew, tray (tray length 1.8 - 3.2), pod = 'service' | 'toolboxes' | 'none', flag, ride (body
    lift, 0 - 0.15), steer (front wheels, degrees).
    Sockets: hitch, deck (tray deck centre on the centreline), deck_free (centre of the part of the
    deck that the pod leaves free), roof, beacon."""
    if pod not in ('service', 'toolboxes', 'none'):
        raise ValueError("Ute.Service pod must be 'service', 'toolboxes' or 'none'")
    ride = max(0.0, min(0.15, ride))
    cab = cab_light(crew=crew)
    rear = body_light_tray(length=tray)
    c, r, xo = _light_rolling(b, cab, rear, ride=ride, tyre=TYRE_4X4, front_extra=0.16, steer=steer)
    deck = _at(r, "deck")
    back = _at(r, "back")
    roof = _at(c, "roof")
    cb = _at(c, "back").x
    xh = cb - 0.10                                           # just behind the headboard
    zd = deck.z
    xbump = xo + coll_bounds(cab)[1].x
    m = b.buf()
    _bullbar(m, xbump - 0.06, ride)
    _hitch(b, m, back.x, ride)
    # roof beacon on a light bar
    m.box((0.10, 0.9, 0.05), at=(roof.x, 0, roof.z + 0.025), mat="dark")
    m.cyl(0.09, 0.16, axis='Z', at=(roof.x, 0, roof.z + 0.13), mat="accent", segs=8)
    b.socket("beacon", at=(roof.x, 0, roof.z + 0.21))
    if flag:
        xf, yf, zf = xbump + 0.04, -0.80, ride + 0.98
        m.box((0.12, 0.14, 0.05), at=(xf, yf + 0.02, zf - 0.02), mat="dark")               # bracket on the bar
        m.cyl(0.05, 0.25, axis='Z', at=(xf, yf, zf + 0.12), mat="metal", segs=6)           # spring base
        m.tube((xf, yf, zf + 0.2), (xf - 0.25, yf, 4.5), 0.025, mat="dark", segs=5, r2=0.015)
        m.box((0.36, 0.02, 0.28), at=(xf - 0.25 - 0.18, yf, 4.34), mat="accent")
    # mine-spec markings: reflective stripe along the doors and the tray sides, call-sign plate on the doors
    hw = STD["LIGHT_W"] / 2
    xd0 = xo - 0.62                                          # behind the front arch
    for s in (1, -1):
        m.box((xd0 - cb - 0.06, 0.02, 0.22), at=((xd0 + cb) / 2, s * (hw + 0.005), ride + 0.58), mat="accent")
        m.box((0.34, 0.02, 0.24), at=(cb + 0.42, s * (hw + 0.005), ride + 1.00), mat="dark")
        m.box((tray - 0.16, 0.02, 0.20), at=(cb - tray / 2, s * (hw + 0.012), zd + 0.13), mat="accent")
    m.box((0.02, 2 * hw - 0.2, 0.20), at=(back.x - 0.012, 0, zd + 0.13), mat="accent")
    # cross toolbox behind the headboard
    x = xh - 0.30
    m.box((0.52, 1.76, 0.50), at=(x, 0, zd), origin='b', mat="metal")
    m.box((0.56, 1.80, 0.04), at=(x, 0, zd + 0.50), origin='b', mat="body")
    x_free0 = xh - 0.62
    x_free1 = back.x + 0.10
    free = x_free0 - x_free1
    b.socket("deck", at=(deck.x, 0, zd))
    if pod == 'service' and free > 1.2:
        # tank pod with filler and pump box, hose reel at the tail, spare wheel lying on the deck
        tl = min(1.15, free - 0.75)
        xt = x_free0 - tl / 2 - 0.05
        m.box((tl, 1.25, 0.62), at=(xt, 0.26, zd + 0.06), origin='b', mat="body", taper=(0.96, 0.94))
        for s in (1, -1):
            m.box((0.08, 1.30, 0.06), at=(xt + s * tl * 0.32, 0.26, zd), origin='b', mat="dark")
        m.cyl(0.08, 0.08, axis='Z', at=(xt + tl * 0.25, 0.45, zd + 0.72), mat="dark", segs=6)
        m.box((0.36, 0.30, 0.34), at=(xt - tl * 0.2, -0.05, zd + 0.68), origin='b', mat="metal")
        xr = x_free1 + 0.30
        m.cyl(0.26, 0.42, axis='Y', at=(xr, 0.50, zd + 0.34), mat="dark", segs=10)
        for s in (1, -1):
            m.cyl(0.31, 0.03, axis='Y', at=(xr, 0.50 + s * 0.22, zd + 0.34), mat="accent", segs=10)
        m.box((0.40, 0.56, 0.06), at=(xr, 0.50, zd), origin='b', mat="dark")
        b.add(wheel_road(d=TYRE_4X4[0], w=TYRE_4X4[1], rim=0.46, style="car"),
              at=(xt + 0.05, -0.56, zd + TYRE_4X4[1] / 2 + 0.01), rot=(-90, 0, 0), name="spare")
        b.socket("deck_free", at=((xt - tl / 2 + xr + 0.3) / 2, -0.3, zd))
    elif pod == 'toolboxes' and free > 0.9:
        bl = min(1.4, free - 0.2)
        for s in (1, -1):
            m.box((bl, 0.48, 0.55), at=(x_free0 - bl / 2 - 0.04, s * 0.70, zd), origin='b', mat="metal")
            m.box((bl + 0.03, 0.50, 0.03), at=(x_free0 - bl / 2 - 0.04, s * 0.70, zd + 0.55), origin='b', mat="body")
        b.socket("deck_free", at=((x_free0 + x_free1) / 2, 0, zd))
    else:
        b.socket("deck_free", at=((x_free0 + x_free1) / 2, 0, zd))
    b.commit("glue", m)
    b.socket("roof", at=roof)


# ----------------------------------------------------------------------------------------------
LOADS = ('vessel', 'column', 'transformer', 'bridge_beam', 'module')
SPLIT_LOADS = ('bridge_beam', 'column', 'vessel')


@vehicle("SPMT", show=[{}, dict(modules=2, load='vessel'), dict(lines=4, modules=2, layout='split', load='bridge_beam'),
                       dict(modules=2, load='module', steer_angle=20.0)])
def spmt(b, lines=6, modules=1, layout='side', powerpack=True, powerpacks=1, load=None, load_length=0.0,
         steer_angle=0.0, cab=False):
    """Self-propelled modular transporter (Scheuerle / Goldhofer / Kamag SPMT): one or two A.SPMT.Module
    (6-line by default) with P.PowerPack.SPMT, optionally carrying a heavy load (P.Load.*) sized to the
    deck.  layout: 'side' = two modules coupled side by side into one 4.88 m wide deck, driven by ONE
    power pack hung centrally on a spreader beam across both rear faces (powerpacks=2: one per file);
    'end' = two modules coupled end to end, one power pack on the rear; 'split' = two separate
    transporters, each with its own power pack on its outer end, standing under the two support points
    of a long load (the way bridge girders and long columns travel) - needs modules=2 and a load.
    ORIGIN: on the ground at the centre of the vehicle INCLUDING the power pack(s) (so with one power
    pack the deck centre - socket 'load' - is 1.75 m ahead of the origin; 'split' is symmetric).
    Overall (6 lines): deck 8.4 x 2.43 at 1.5 m; with power pack 11.9 L; two files side by side 4.88 W;
    two modules end to end 16.9 + 3.5; split 2 x 4 lines under a 30 m girder: 30.7 L.
    Params: lines (axle lines per module, 4 | 6), modules (1 | 2), layout 'side' | 'end' | 'split',
    powerpack (False = none), powerpacks (1 | 2, 'side' layout only), load = None | 'vessel' | 'column' |
    'transformer' | 'bridge_beam' | 'module' ('split': 'bridge_beam' | 'column' | 'vessel'),
    load_length (0 = sized to the deck; 'split': 30 m), steer_angle (crab steering of every axle unit,
    degrees), cab (drive cab on the power pack).
    RIG: cargo (the load).
    Sockets: load (centre of the combined deck top - a load's origin; 'split': midway between the two
    transporters at deck level), front (outer face of the front coupling lugs), rear (same at the rear /
    power-pack end, rotated 180 deg), deck_front, deck_rear (ends of the deck plate), load_top (with a
    load)."""
    if layout not in ('side', 'end', 'split'):
        raise ValueError("SPMT layout must be 'side', 'end' or 'split'")
    if modules not in (1, 2):
        raise ValueError("SPMT modules must be 1 or 2")
    if lines not in (4, 6):
        raise ValueError("SPMT lines must be 4 or 6 (the standard modules)")
    if powerpacks not in (1, 2):
        raise ValueError("SPMT powerpacks must be 1 or 2")
    if load is not None and load not in LOADS:
        raise ValueError("SPMT load must be None or one of %s" % (LOADS,))
    split = layout == 'split'
    if split and (modules != 2 or load not in SPLIT_LOADS):
        raise ValueError("SPMT layout='split' needs modules=2 and load in %s" % (SPLIT_LOADS,))
    mod = spmt_module(lines=lines, steer_angle=steer_angle)
    Lm = sock(mod, "front").x - sock(mod, "rear").x
    lug = coll_bounds(mod)[1].x - sock(mod, "front").x
    W = STD["SPMT_W"]
    zd = sock(mod, "deck").z
    pp = powerpack_spmt(cab=cab)
    ppl = dims(pp).x if powerpack else 0.0
    wide = modules == 2 and layout == 'side'
    c = None
    if split:
        Lb = load_length or 30.0
        if load == 'bridge_beam':
            c = load_bridge_beam(length=round(Lb, 1))
            xs = (sock(c, "bolster_f").x, sock(c, "bolster_r").x)
        else:
            c = load_vessel(length=round(Lb, 1), d=3.6, style='column' if load == 'column' else 'drum')
            xs = (sock(c, "saddle_f").x, sock(c, "saddle_r").x)
        if xs[0] - xs[1] < Lm + 1.0:
            raise ValueError("SPMT split: the load is too short for two %d-line transporters" % lines)
        xo = 0.0
        pos = [(xs[0], 0.0), (xs[1], 0.0)]
        x_front, x_rear = xs[0] + Lm / 2, xs[1] - Lm / 2
    else:
        if modules == 1:
            pos = [(0.0, 0.0)]
        elif layout == 'side':
            pos = [(0.0, (W + 0.02) / 2), (0.0, -(W + 0.02) / 2)]
        else:
            pos = [((Lm + 0.10) / 2, 0.0), (-(Lm + 0.10) / 2, 0.0)]
        Ld = 2 * Lm + 0.10 if (modules == 2 and layout == 'end') else Lm
        Wd = 2 * W + 0.02 if wide else W
        two_pp = wide and powerpacks == 2
        beam = 0.30 if (wide and powerpack and not two_pp) else 0.0       # spreader beam for the single pack
        xo = (ppl + beam) / 2                                             # deck + power pack centred
        x_front, x_rear = xo + Ld / 2, xo - Ld / 2
    insts = [b.add(mod, at=(x + xo, y, 0), name=f"module_{i + 1}") for i, (x, y) in enumerate(pos)]
    if powerpack:
        if split:
            b.attach(pp, to=insts[0], socket="front", name="powerpack_1")
            b.attach(pp, to=insts[1], socket="rear", name="powerpack_2")
        elif wide and not two_pp:
            m = b.buf()
            m.box((beam, 2 * W - 0.5, 0.26), at=(x_rear - beam / 2, 0, zd - 0.28), origin='b', mat="metal")
            for y in (-(W + 0.02) / 2, (W + 0.02) / 2):                   # pin plates onto the modules' lugs
                for dy in (-0.52, 0.52):
                    m.box((0.12, 0.16, 0.34), at=(x_rear - 0.02, y + dy, zd - 0.32), origin='b', mat="dark")
            b.commit("spreader", m)
            b.add(pp, at=(x_rear - beam, 0, zd), rot=(0, 0, 180), name="powerpack_1")
        else:
            rear_mods = insts if wide else insts[-1:]
            for i, im in enumerate(rear_mods):
                mirror = (1, -1, 1) if (cab and len(rear_mods) == 2 and i == 0) else 1.0
                b.attach(pp, to=im, socket="rear", scale=mirror, name=f"powerpack_{i + 1}")
    b.socket("load", at=(xo, 0, zd))
    b.socket("front", at=(x_front + lug, 0, zd))
    b.socket("rear", at=(x_rear - lug, 0, zd), rot=(0, 0, 180))
    b.socket("deck_front", at=(x_front, 0, zd))
    b.socket("deck_rear", at=(x_rear, 0, zd), rot=(0, 0, 180))
    if load is None:
        return
    if c is None:
        ll = load_length
        if load == 'vessel':
            c = load_vessel(length=round(ll or min(Ld * 1.45, Ld + 5.0), 1), d=4.2 if wide else 3.2)
        elif load == 'column':
            c = load_vessel(length=round(ll or min(Ld * 1.8, Ld + 9.0), 1), d=4.2 if wide else 3.0, style='column')
        elif load == 'transformer':
            c = load_transformer(length=round(ll or min(8.0, Ld * 0.8), 1), width=3.0 if wide else 2.4,
                                 height=4.0 if wide else 3.2, radiators=wide)
        elif load == 'bridge_beam':
            c = load_bridge_beam(length=round(ll or Ld * 1.5, 1), n=2 if wide else 1)
        else:
            c = load_module(length=round(ll or Ld * 1.15, 1), width=round(Wd * 1.2, 1) if wide else 3.6,
                            height=6.0 if wide else 4.2, levels=3 if wide else 2)
    b.rig(b.add(c, at=(xo, 0, zd), name="load"), name="cargo")
    b.socket("load_top", at=(xo, 0, zd + sock(c, "top").z))
