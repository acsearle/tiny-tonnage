"""Rail vehicles: diesel locomotives, freight wagons and a sample train.

All rail vehicles have their ORIGIN at TOP OF RAIL (z=0) at the centre of the vehicle, +X = front.
Every vehicle exports `coupler_front` / `coupler_rear` at the PULLING FACES of its couplers (rear
rotated 180 deg), so vehicles chain with
    b.attach(next, to=prev, socket="coupler_rear", child_socket="coupler_front")
and the knuckles of neighbours meet (see V.Train).  On a P.Track.Rail panel lying on the ground,
place rail vehicles at z = STD['RAIL_TOP']."""
from mvk.core import vehicle, STD, sock, sockets, dims
from mvk.parts.rail import coupler_rail
from mvk.parts.cabs import cab_loco
from mvk.parts.chassis import underframe_wagon
from mvk.parts.bodies import body_tank_rail, body_hopper_rail, load_heap, container_painted
from mvk.parts.loco import frame_loco, hood_loco, body_gondola_rail, underframe_well, LOCO_PIVOT_Z
from mvk.assemblies.running_gear import bogie_rail
from mvk.assemblies.road import load_pipes, load_lumber

CZ = STD["COUPLER_Z"]
DZ = STD["RAIL_DECK_Z"]


def _striker():
    """Distance from a coupler's striker plate (vehicle end sill) to its pulling face."""
    return -sock(coupler_rail(), "striker").x


def _couplers(b, inst, front, rear):
    """P.Coupler.Rail on the end-sill sockets `front` / `rear` of instance `inst` (pointing outwards
    whatever the rotation of the rear socket), and the vehicle's coupler_front / coupler_rear sockets
    at the pulling faces."""
    cp = coupler_rail()
    so = _striker()
    S = sockets(inst.instance_collection)
    xf = (inst.matrix_basis @ S[front]).translation
    xr = (inst.matrix_basis @ S[rear]).translation
    b.rig(b.add(cp, at=(xf.x + so, 0, xf.z), name="coupler_front"), name="coupler_front", shank=so)
    b.rig(b.add(cp, at=(xr.x - so, 0, xr.z), rot=(0, 0, 180), name="coupler_rear"), name="coupler_rear", shank=so)
    b.solver("rail", pivots=["pivot_front", "pivot_rear"], couplers=["coupler_front", "coupler_rear"])
    b.socket("coupler_front", at=(xf.x + so, 0, xf.z))
    b.socket("coupler_rear", at=(xr.x - so, 0, xr.z), rot=(0, 0, 180))


def _body_wagon(b, body, bogie_sockets=("bogie_f", "bogie_r"), coupler_sockets=("coupler_f", "coupler_r")):
    """Self-supporting wagon body (own sills) at deck height on two freight bogies, with centre-plate
    packers between the bogie pivots and the body sill where the body's bogie sockets sit above the pivots,
    and couplers.  Returns the body instance."""
    bog = bogie_rail()
    pz = sock(bog, "pivot").z
    bi = b.add(body, at=(0, 0, DZ), name="body")
    m = b.buf()
    packed = False
    for s, pivot in zip(bogie_sockets, ("pivot_front", "pivot_rear")):
        p = sock(body, s)
        b.rig(b.add(bog, at=(p.x, 0, 0), name=s), name=pivot)
        zb = DZ + p.z
        if zb - pz > 0.005:
            # centre plate + bolster packer filling the gap between pivot and sill
            m.cyl(0.24, zb - pz, axis='Z', at=(p.x, 0, (zb + pz) / 2), mat="metal", segs=10)
            m.box((0.42, 1.4, 0.10), at=(p.x, 0, zb - 0.04), origin="b")
            packed = True
    if packed:
        b.commit("bolsters", m)
    _couplers(b, bi, *coupler_sockets)
    return bi


def _under_wagon(b, uf):
    """P.Underframe.Wagon on two freight bogies with couplers.  Returns the underframe instance."""
    bog = bogie_rail()
    f = b.add(uf, name="underframe")
    for s, pivot in (("bogie_front", "pivot_front"), ("bogie_rear", "pivot_rear")):
        b.rig(b.attach(bog, to=f, socket=s, child_socket="pivot", name=s), name=pivot)
    _couplers(b, f, "coupler_front", "coupler_rear")
    return f


def _panel(m, xs, y, z0, z1, rib=0.055):
    """Bay of a ribbed wagon side between xs, painted in 'trim' on both sides (y = sheet)."""
    for sy in (1, -1):
        m.box((xs[1] - xs[0] - 2 * rib, 0.03, z1 - z0), at=((xs[0] + xs[1]) / 2, sy * y, z0), origin='b', mat="trim")


# ------------------------------------------------------------------------------------------------
# locomotives
# ------------------------------------------------------------------------------------------------
def _loco(b, length, bog, deck_z, width=3.1, plough=True, tank=True):
    """Frame (P.Frame.Loco sized from the bogie `bog`) + bogies + couplers.  `length` is over the coupler
    pulling faces.  Values are rounded / defaults are omitted so that the standard locos instance the
    plain showcased parts.  Returns (frame collection, frame instance)."""
    kw = dict(length=round(length - 2 * _striker(), 2), width=width, deck_z=deck_z,
              bogie_len=round(dims(bog).x, 1), plough=plough, tank=tank)
    pz = sock(bog, "pivot").z
    if abs(pz - LOCO_PIVOT_Z) > 1e-6:
        kw["pivot_z"] = pz
    fr = frame_loco(**kw)
    f = b.add(fr, name="frame")
    for s, pivot in (("bogie_front", "pivot_front"), ("bogie_rear", "pivot_rear")):
        b.rig(b.attach(bog, to=f, socket=s, child_socket="pivot", name=s), name=pivot)
    _couplers(b, f, "coupler_front", "coupler_rear")
    return fr, f


def _exhaust(b, L, H, x, z, blister=True, flip=False):
    """Rig point 'smoke' over the stack of a long P.Hood.Loco of length L, height H standing at (x, z)."""
    lr, la = min(3.4, max(1.5, 0.22 * L)), min(2.0, max(0.9, 0.13 * L))
    lb = min(1.8, max(1.0, 0.12 * L)) + 0.09 if blister else 0.0
    x0, x1 = -L / 2 + lr + 0.12, L / 2 - la - lb - 0.08
    xs = x0 + 0.4 * (x1 - x0)
    b.rig(b.empty("smoke", at=(x + (-xs if flip else xs), 0, z + H + 0.4)), name="smoke", rate=0.6)


_HOOD_H = 2.65          # default long-hood height of P.Hood.Loco
STRIPE = (0.60, 0.98)   # livery band above the walkway: below the cab windows, clear of the doors' top edges


def _stripe(m, x0, x1, y, z, slash=0):
    """Livery band in 'trim' on both sides at half width y, from x0 to x1; slash = +-1 ends it in a rising sweep at x1 / x0."""
    z0, z1 = z + STRIPE[0], z + STRIPE[1]
    for sy in (1, -1):
        m.box((x1 - x0, 0.03, z1 - z0), at=((x0 + x1) / 2, sy * y, z0), origin='b', mat="trim")
        if slash:
            xe = x1 if slash > 0 else x0
            for k in (0, 1):                                        # two slanted bars behind the band
                a = xe - slash * (0.55 + 0.75 * k)
                m.extrude([(a, z1), (a - slash * 0.42, z1), (a - slash * 0.95, z1 + 0.55), (a - slash * 0.53, z1 + 0.55)], 0.03,
                          plane='XZ', at=(0, sy * y, 0), mat="trim")


def _pilots(m, fr, W, z0=0.66):
    """Hazard chevrons on the end plates of a loco frame, a reflective line along the sills."""
    dz, hx = sock(fr, "deck").z, sock(fr, "deck_front").x
    for s in (1, -1):
        for sy in (1, -1):
            for k in range(3):
                y = 0.50 + 0.36 * k
                q = [(y, z0), (y + 0.18, z0), (min(y + 0.42, W / 2 - 0.02), z0 + 0.36), (y + 0.24, z0 + 0.36)]
                m.extrude([(sy * u, v) for u, v in q], 0.03, plane='YZ', at=(s * hx, 0, 0), mat="trim")
        m.box((2 * hx - 1.6, 0.02, 0.10), at=(0, s * (W / 2 + 0.003), dz - 0.24), origin='b', mat="trim")


def _patches(m, x0, x1, y, z, pitch=1.5, w=0.35):
    """Yellow reflector patches along a wagon's sill."""
    n = max(2, int(round((x1 - x0) / pitch)))
    for sy in (1, -1):
        for i in range(n):
            m.box((w, 0.02, 0.09), at=(x0 + (x1 - x0) * (i + 0.5) / n, sy * y, z), mat="accent")


@vehicle("Loco.Diesel", show=[{}])
def loco_diesel(b, length=22.3, cab_height=2.75, hood_height=_HOOD_H):
    """Heavy-haul six-axle (Co-Co) diesel-electric hood unit, GE ES44AC / EMD SD70ACe class, as used on
    mine-to-port ore and coal trains.  P.Frame.Loco on two A.Bogie.Rail(axles=3, loco=True); from the
    front: end platform, wide low nose (P.Hood.Loco short, 2.5 wide x 1.5 high), full-width P.Cab.Loco,
    long engine hood (P.Hood.Loco long: aux cabinet, dynamic-brake blister, engine doors, exhaust, winged
    radiator with roof fans), rear platform; P.Coupler.Rail both ends.
    ORIGIN: top of rail, centre of the loco (mid-way between the coupler faces), +X = cab end.
    Size (default): 22.3 m over coupler faces (21.2 over pilots), 3.1 wide, 4.67 high (cab roof 4.47
    + horns); bogie centres 13.6 m; walkway deck 1.72 above rail.
    Parameters: length (over coupler pulling faces, 18..25; the long hood takes up the difference);
    cab_height (cab floor to roof crown, 2.4..2.85 = within the 4.75 m loading gauge); hood_height (long
    hood above the deck, 2.2..cab_height).
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), cab_roof, hood_top,
    deck (walkway level at the centre)."""
    if not 18.0 <= length <= 25.0:
        raise ValueError("V.Loco.Diesel: length must be 18..25")
    if not 2.4 <= cab_height <= 2.85:
        raise ValueError("V.Loco.Diesel: cab_height must be 2.4..2.85")
    if not 2.2 <= hood_height <= cab_height:
        raise ValueError("V.Loco.Diesel: hood_height must be 2.2..cab_height")
    W = 3.1
    bog = bogie_rail(axles=3, loco=True, wheelbase=2.0)
    fr, f = _loco(b, length, bog, 1.72, width=W)
    dz = sock(fr, "deck").z
    xf, xr = sock(fr, "deck_front").x, sock(fr, "deck_rear").x
    plat, nose_l, cab_l = 1.0, 2.4, 2.8
    nose = hood_loco(style='short', length=nose_l, deck_w=W)
    cab = cab_loco(width=3.0, length=cab_l, height=cab_height, ends=2)
    x = xf - plat
    b.add(nose, at=(x - nose_l / 2, 0, dz), name="nose")
    x -= nose_l
    b.add(cab, at=(x - cab_l / 2, 0, dz), name="cab")
    b.socket("cab_roof", at=(x - cab_l / 2, 0, dz + cab_height))
    x -= cab_l
    hood_l = round(x - (xr + plat), 2)
    hood = hood_loco(style='long', length=hood_l, deck_w=W,
                     height=None if abs(hood_height - _HOOD_H) < 1e-6 else hood_height)
    b.add(hood, at=(x - hood_l / 2, 0, dz), name="hood")
    _exhaust(b, hood_l, hood_height, x - hood_l / 2, dz)
    m = b.buf()                                                     # livery: a band from the nose to the radiator
    _pilots(m, fr, W)
    xn, la, lr = xf - plat, min(2.0, max(0.9, 0.13 * hood_l)), min(3.4, max(1.5, 0.22 * hood_l))
    _stripe(m, xn - nose_l + 0.02, xn, 1.25, dz)
    for sy in (1, -1):
        m.box((0.03, 0.88, STRIPE[1] - STRIPE[0]), at=(xn, sy * 0.81, dz + STRIPE[0]), origin='b', mat="trim")
    _stripe(m, x + 0.02, x + cab_l - 0.02, 1.47, dz)
    _stripe(m, x - la, x, 1.17, dz)
    _stripe(m, x - hood_l + lr + 0.05, x - la, 1.05, dz, slash=-1)
    b.commit("livery", m)
    b.socket("hood_top", at=(x - hood_l / 2, 0, dz + hood_height))
    b.socket("deck", at=(0, 0, dz))


@vehicle("Loco.Shunter", show=[{}, dict(cab='centre')])
def loco_shunter(b, length=14.0, cab='end'):
    """Four-axle (Bo-Bo) diesel switcher / shunter for yards, mine loaders and port sidings (EMD
    SW1500 / MP15 class with cab='end'; centre-cab industrial switcher, GE 80-tonner / Vossloh G6
    style, with cab='centre').  Same kit parts as V.Loco.Diesel at other parameters: P.Frame.Loco
    (lower deck, short tank, plough=False: flat yard pilots with footboards) on two
    A.Bogie.Rail(loco=True, wheelbase=2.4), P.Cab.Loco, P.Hood.Loco (flush radiator at the front, no
    blister), couplers.
    ORIGIN: top of rail, centre of the loco, +X = front (radiator end of the main hood).
    Size: `length` (14.0) over coupler faces, 3.0 wide, 4.45 high; deck 1.56 above rail; bogie centres
    length - 7.1.
    Parameters: length (11.5..17); cab 'end' (cab at the rear, one long hood 2.15 high that the cab looks
    along) | 'centre' (cab amidships between a long 1.85 m front hood and a lower, shorter rear hood).
    Sockets: coupler_front / coupler_rear (pulling faces), cab_roof, deck."""
    if cab not in ('end', 'centre'):
        raise ValueError("V.Loco.Shunter: cab must be 'end' or 'centre'")
    if not 11.5 <= length <= 17.0:
        raise ValueError("V.Loco.Shunter: length must be 11.5..17")
    bog = bogie_rail(loco=True, wheelbase=2.4)
    W = 3.0
    fr, f = _loco(b, length, bog, 1.56, width=W, plough=False)
    dz = sock(fr, "deck").z
    xf, xr = sock(fr, "deck_front").x, sock(fr, "deck_rear").x
    plat, cab_l, cab_h = 0.85, 2.6, 2.7
    cabc = cab_loco(width=2.9, length=cab_l, height=cab_h, ends=2)
    if cab == 'end':
        xc = xr + plat + cab_l / 2
        hood_l = round((xf - plat) - (xc + cab_l / 2), 2)
        hood = hood_loco(length=hood_l, height=2.15, width=1.9, deck_w=W, blister=False, wings=False)
        b.add(hood, at=(xf - plat - hood_l / 2, 0, dz), rot=(0, 0, 180), name="hood")
        _exhaust(b, hood_l, 2.15, xf - plat - hood_l / 2, dz, blister=False, flip=True)
    else:
        hood_h = 1.85
        span = (xf - plat) - (xr + plat) - cab_l
        l1 = round(span * 0.62, 2)
        l2 = round(span - l1, 2)
        xc = xf - plat - l1 - cab_l / 2
        hood = hood_loco(length=l1, height=hood_h, width=1.9, deck_w=W, blister=False, wings=False)
        b.add(hood, at=(xf - plat - l1 / 2, 0, dz), rot=(0, 0, 180), name="hood")
        _exhaust(b, l1, hood_h, xf - plat - l1 / 2, dz, blister=False, flip=True)
        rear = hood_loco(style='short', length=l2, height=hood_h - 0.3, width=1.9, deck_w=W)
        b.add(rear, at=(xr + plat + l2 / 2, 0, dz), rot=(0, 0, 180), name="hood_rear")
    b.add(cabc, at=(xc, 0, dz), name="cab")
    m = b.buf()
    _pilots(m, fr, W, 0.55)
    _stripe(m, xc - cab_l / 2 + 0.02, xc + cab_l / 2 - 0.02, 1.42, dz)
    lh = hood_l if cab == 'end' else l1
    la, lr, x0 = min(2.0, max(0.9, 0.13 * lh)), min(3.4, max(1.5, 0.22 * lh)), xc + cab_l / 2
    _stripe(m, x0, x0 + la, 1.07, dz)
    _stripe(m, x0 + la, x0 + lh - lr - 0.05, 0.95, dz, slash=1)
    if cab == 'centre':
        _stripe(m, xr + plat, xr + plat + l2, 0.95, dz)
    b.commit("livery", m)
    b.socket("cab_roof", at=(xc, 0, dz + cab_h))
    b.socket("deck", at=(0, 0, dz))


# ------------------------------------------------------------------------------------------------
# wagons
# ------------------------------------------------------------------------------------------------
@vehicle("Wagon.Flat", show=[{}, dict(load='pipes'), dict(length=18.5, load='lumber')])
def wagon_flat(b, length=14.0, load=None):
    """Bogie flat wagon: P.Underframe.Wagon('flat') on two freight A.Bogie.Rail with P.Coupler.Rail,
    optionally carrying a deck load (the same P.Load.Pipes / P.Load.Lumber as the road flatbeds).
    ORIGIN: top of rail, wagon centre.
    Size: length over headstocks (default 14.0; +1.1 = 15.1 over coupler faces), 2.7 wide, deck
    1.10 above rail (STD RAIL_DECK_Z); 2.36 high with pipes, 2.96 with lumber.
    Parameters: length (over headstocks, 9..25); load None | 'pipes' (steel pipes, e.g. slurry / water
    line for the mine; 12 m lengths at most) | 'lumber' (strapped timber packs / general cargo, filling
    the deck less >= 0.6 m at each end).
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), deck (centre of the deck
    top), deck_front / deck_rear (deck ends), load (= deck), top (top of the load, = deck when empty)."""
    if load not in (None, 'pipes', 'lumber'):
        raise ValueError("V.Wagon.Flat: load must be None, 'pipes' or 'lumber'")
    uf = underframe_wagon(length=length, style='flat')
    f = _under_wagon(b, uf)
    d = sock(uf, "deck")
    top = d
    m = b.buf()                                                     # plank deck, painted side sills and headstocks
    hw, hl = 1.35, length / 2
    n = 6
    for i in range(n):
        m.box((length - 0.3, (2 * hw - 0.3) / n - 0.04, 0.03), at=(0, (i - (n - 1) / 2) * (2 * hw - 0.3) / n, d.z - 0.005), origin='b', mat="timber")
    for s in (1, -1):
        m.box((length, 0.03, 0.24), at=(0, s * (hw + 0.005), d.z - 0.25), origin='b')
        for sy in (1, -1):
            m.box((0.03, 0.95, 0.24), at=(s * (hl + 0.005), sy * 0.86, d.z - 0.25), origin='b')
    _patches(m, -hl, hl, hw + 0.016, d.z - 0.13, 2.4)
    b.commit("dress", m)
    if load:
        ll = float(int(sock(uf, "deck_front").x - sock(uf, "deck_rear").x - 1.2 + 1e-6))     # whole metres
        c = load_pipes(length=min(ll, 12.0)) if load == 'pipes' else load_lumber(length=ll)
        b.attach(c, to=f, socket="deck", name="load")
        top = d + sock(c, "top")
    for s in ("deck", "deck_front", "deck_rear"):
        b.socket(s, at=sock(uf, s))
    b.socket("load", at=d)
    b.socket("top", at=top)


@vehicle("Wagon.Container", show=[{}, dict(load='20+20'), dict(load='2x40')])
def wagon_container(b, load='40', tint=0):
    """Intermodal container wagon.
    load '40' | '40hc' | '20+20' | '20' | 'tanks' (two 20 ft tank containers) | None (empty): skeletal
         spine wagon (P.Underframe.Wagon 'spine', 14.0 m, container seat 1.10 above rail);
    load '2x40' | 'well' (empty): stand-alone 40 ft double-stack WELL wagon (P.Underframe.Well, 18.4 m
         over headstocks, 3.0 m end platforms, well floor 0.33 above rail) with a 40 ft box in the well
         and a 40 ft high-cube stacked on its 'top' socket.
    Containers are P.Container.Painted, doors towards the rear; tint = colour 0..5 of the first one, a second gets another.
    ORIGIN: top of rail, wagon centre.
    Size: spine 14.0 over headstocks (15.1 over coupler faces), 2.44 wide, 3.69 high with a standard
    box; well 18.4 (19.5 over coupler faces, as the real 64 ft car), 3.1 wide, 5.82 high double-stacked.
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), deck (centre of the
    container seat plane / well floor), top (top of the load, or = deck when empty)."""
    spine = (None, '40', '40hc', '20+20', '20', 'tanks')
    if load not in spine + ('2x40', 'well'):
        raise ValueError(f"V.Wagon.Container: load must be one of {spine + ('2x40', 'well')}")
    uf = underframe_well() if load in ('2x40', 'well') else underframe_wagon(style='spine')
    f = _under_wagon(b, uf)
    d = sock(uf, "deck")
    top = d.z
    m = b.buf()                                                     # sills / spine in the wagon's own colour
    if load in ('2x40', 'well'):
        hx, hw, zt = 9.2, 1.55, DZ
        for s in (1, -1):
            m.box((2 * hx - 0.02, 0.02, 0.27), at=(0, s * (hw + 0.003), zt - 0.32), origin='b')
            for sy in (1, -1):
                m.box((0.02, 1.1, 0.27), at=(s * (hx + 0.003), sy * 0.95, zt - 0.32), origin='b')
        _patches(m, -hx, hx, hw + 0.012, zt - 0.18, 2.4)
    else:
        hx = 7.0
        for s in (1, -1):
            m.box((6.2, 0.03, 0.36), at=(0, s * 0.33, 0.52), origin='b')
            m.box((1.3, 2.2, 0.015), at=(s * (hx - 0.66), 0, DZ - 0.10), origin='b') if load is None else None
            for sy in (1, -1):
                m.box((0.02, 0.85, 0.27), at=(s * (hx + 0.005), sy * 0.72, 0.72), origin='b')
                m.box((0.12, 0.02, 0.27), at=(s * (hx - 0.07), sy * 1.155, 0.72), origin='b', mat="accent")
        _patches(m, -3.0, 3.0, 0.35, 0.70, 2.0)
    b.commit("dress", m)
    if load in ('40', '40hc'):
        c = container_painted(length=40, high_cube=load == '40hc', tint=tint)
        b.attach(c, to=f, socket="deck", name="container")
        top += sock(c, "top").z
    elif load == '20':
        c = container_painted(tint=tint)
        b.attach(c, to=f, socket="deck", name="container")
        top += sock(c, "top").z
    elif load in ('20+20', 'tanks'):
        st = 'tank' if load == 'tanks' else 'dry'
        c1, c2 = container_painted(tint=tint, style=st), container_painted(tint=(tint + 2) % 6, style=st)
        # 20 ft boxes butt against the ends of the 40 ft seat plane (76 mm ISO gap in the middle)
        b.attach(c1, to=f, socket="deck_front", child_socket="front", name="container_f")
        b.attach(c2, to=f, socket="deck_rear", child_socket="rear", name="container_r")
        top += sock(c1, "top").z
    elif load == '2x40':
        c1 = container_painted(length=40, tint=tint)
        c2 = container_painted(length=40, high_cube=True, tint=(tint + 2) % 6)
        lo = b.attach(c1, to=f, socket="deck", name="container_lower")
        b.attach(c2, to=lo, socket="top", name="container_upper")
        top += sock(c1, "top").z + sock(c2, "top").z
    b.socket("deck", at=d)
    b.socket("top", at=(0, 0, top))


@vehicle("Wagon.Tank", show=[{}])
def wagon_tank(b, length=13.0, d=2.9):
    """Bogie tank wagon (fuel / chemicals / acid for the mine): P.Body.Tank.Rail (frameless tank with
    stub sills, dome platform, side and end ladders) on two freight A.Bogie.Rail with couplers.
    ORIGIN: top of rail, wagon centre.
    Size: `length` (13.0) over headstocks (14.1 over coupler faces), 3.0 wide, 4.34 high.
    Parameters: length; d (tank diameter).
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), top (dome), outlet
    (bottom discharge valve)."""
    body = body_tank_rail(length=length, d=d)
    _body_wagon(b, body)
    r = min(d, 2.9) / 2
    m, zc = b.buf(), DZ + 0.08 + r
    for x in (-0.31 * length, 0.31 * length):                       # painted belts, hazard diamonds, sill reflectors
        m.cyl(r + 0.012, 0.9, axis='X', at=(x, 0, zc), segs=18, mat="trim")
    for s in (1, -1):
        m.box((0.34, 0.03, 0.34), at=(s * 0.16 * length, s * (r + 0.01), zc), rot=(0, 45, 0), mat="hivis")
        m.box((0.34, 0.03, 0.34), at=(-s * 0.16 * length, s * (r + 0.01), zc), rot=(0, 45, 0), mat="hivis")
    b.commit("marks", m)
    for s in ("top", "outlet"):
        p = sock(body, s)
        b.socket(s, at=(p.x, p.y, p.z + DZ))


def _bulk(b, body, heap):
    """Bulk wagon: body on bogies, optional P.Load.Heap `heap` = (length, width, height) filling it to the
    rim (heap base 0.3 below the rim with a 0.1 skirt, so nothing shows below sloped end sheets)."""
    _body_wagon(b, body)
    t = sock(body, "top")
    if heap:
        b.add(load_heap(length=round(heap[0], 2), width=round(heap[1], 2), height=heap[2], skirt=0.1),
              at=(0, 0, DZ + t.z - 0.3), name="load")
    b.socket("load", at=(0, 0, DZ + sock(body, "load").z))
    b.socket("top", at=(0, 0, DZ + t.z))


@vehicle("Wagon.Hopper", show=[{}, dict(covered=True), dict(load=False)])
def wagon_hopper(b, covered=False, load=True, length=12.5, height=2.7):
    """Bottom-discharge bogie hopper wagon: open coal / aggregate hopper, or covered=True grain /
    cement / fertiliser hopper.  P.Body.Hopper.Rail on two freight A.Bogie.Rail with couplers and,
    for a loaded open wagon, a P.Load.Heap filling it to the rim.
    ORIGIN: top of rail, wagon centre.
    Size: `length` (12.5) over headstocks (13.6 over coupler faces), 2.95 wide, 1.10 + height high
    (3.8 open, 4.25 covered).
    Parameters: covered; load (heap in an open wagon; ignored when covered); length; height (side
    sheets above the deck).
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), top (rim / roof centre),
    load (bay rim plane)."""
    body = body_hopper_rail(length=length, height=height, covered=covered)
    L, W, H = dims(body)
    _bulk(b, body, (L - 1.2, W - 0.3, 0.75) if load and not covered else None)
    m, xt = b.buf(), length / 2 - 0.2                               # band along the top of the sides, reflectors on the sills
    n = max(4, int(round(2 * xt / 0.95)))
    for i in range(n):
        _panel(m, (-xt + 2 * xt * i / n, -xt + 2 * xt * (i + 1) / n), W / 2 - 0.035, DZ + height - 0.62, DZ + height - 0.20)
    _patches(m, -length / 2, length / 2, W / 2 + 0.005, DZ - 0.02)
    b.commit("marks", m)


@vehicle("Wagon.Ore", show=[{}, dict(load=False)])
def wagon_ore(b, load=True):
    """Short, high-sided heavy-haul iron-ore wagon ("ore car") as run in 200+ wagon rakes on Pilbara
    mine-to-port railways and emptied in a rotary dumper: P.Body.Gondola.Rail (plain rectangular tub,
    vertical ends, trough floor between the bogies) on two freight A.Bogie.Rail, couplers, and a
    P.Load.Heap of ore.
    ORIGIN: top of rail, wagon centre.
    Size: 9.4 over headstocks = 10.5 over coupler faces, 3.2 wide, 3.7 high (ore crest 4.1).
    Parameters: load (ore heap on/off).
    Sockets: coupler_front / coupler_rear (pulling faces, rear rotated 180), top (rim centre), load
    (trough floor centre)."""
    body = body_gondola_rail()
    L, W, H = dims(body)
    _bulk(b, body, (L - 0.8, W - 0.3, 0.7) if load else None)
    m, hw, xe = b.buf(), W / 2, 4.4                                 # one end painted: it shows where the rotary coupler is
    n = max(5, int(round(2 * xe / 1.25)))
    p = [-xe + 0.06 + (2 * xe - 0.12) * i / n for i in range(n + 1)]
    _panel(m, (p[-2], p[-1]), hw - 0.075, DZ + 0.02, DZ + 2.43, 0.06)
    for y0, y1 in ((-hw + 0.09, -0.69), (-0.55, 0.55), (0.69, hw - 0.09)):
        for z0, z1 in ((0.05, 1.11), (1.23, 2.43)):
            m.box((0.03, y1 - y0, z1 - z0), at=(xe, (y0 + y1) / 2, DZ + z0), origin='b', mat="trim")
    _patches(m, -4.6, 4.6, hw + 0.005, DZ - 0.15)
    b.commit("marks", m)


# ------------------------------------------------------------------------------------------------
# train
# ------------------------------------------------------------------------------------------------
_KINDS = {
    'ore': lambda i: wagon_ore(),
    'hopper': lambda i: wagon_hopper(),
    'grain': lambda i: wagon_hopper(covered=True),
    'tank': lambda i: wagon_tank(),
    'container': lambda i: wagon_container(load=('40', '20+20', '40hc', 'tanks')[i % 4]),
    'doublestack': lambda i: wagon_container(load='2x40'),
    'flat': lambda i: wagon_flat(load=('pipes', 'lumber', None)[i % 3]),
    'mixed': lambda i: (wagon_container(load='40'), wagon_tank(), wagon_hopper(), wagon_flat(load='pipes'),
                        wagon_container(load='20+20'), wagon_hopper(covered=True))[i % 6],
}


def _count(name, v):
    if isinstance(v, bool) or v != int(v) or v < 0:
        raise ValueError(f"V.Train: {name} must be a non-negative whole number")
    return int(v)


@vehicle("Train", show=[{}, dict(kind='mixed', wagons=5, loco='shunter')])
def train(b, kind='ore', wagons=4, locos=1, loco='diesel', rear_locos=0):
    """Sample consist: `locos` locomotives at the front followed by `wagons` wagons along -X and
    `rear_locos` banking locomotives at the tail (turned round, cab facing -X, as on heavy-haul ore
    trains), chained coupler face to coupler face.
    ORIGIN: top of rail, centre of the whole train, +X = front.
    Size: e.g. default (1 diesel + 4 ore wagons) 64.3 m; width / height of the largest vehicle.
    Parameters: kind 'ore' | 'hopper' | 'grain' | 'tank' | 'container' | 'doublestack' | 'flat' |
    'mixed'; wagons (count); locos (count at the front, 0 allowed); loco 'diesel' (V.Loco.Diesel) |
    'shunter' (V.Loco.Shunter); rear_locos (count at the rear, reversed).
    Sockets: coupler_front / coupler_rear (free coupler faces at the two ends of the train)."""
    if kind not in _KINDS:
        raise ValueError(f"V.Train: kind must be one of {sorted(_KINDS)}")
    if loco not in ('diesel', 'shunter'):
        raise ValueError("V.Train: loco must be 'diesel' or 'shunter'")
    nw, nl, nr = _count("wagons", wagons), _count("locos", locos), _count("rear_locos", rear_locos)
    lc = (loco_diesel() if loco == 'diesel' else loco_shunter()) if nl + nr else None
    consist = [(lc, False)] * nl + [(_KINDS[kind](i), False) for i in range(nw)] + [(lc, True)] * nr
    if not consist:
        raise ValueError("V.Train: empty consist")
    # (distance origin -> leading coupler face, origin -> trailing coupler face) of each vehicle as placed
    ext = [(-sock(c, "coupler_rear").x, sock(c, "coupler_front").x) if flip else
           (sock(c, "coupler_front").x, -sock(c, "coupler_rear").x) for c, flip in consist]
    total = sum(a + r for a, r in ext)
    x = total / 2
    for i, ((c, flip), (a, r)) in enumerate(zip(consist, ext)):
        b.add(c, at=(x - a, 0, 0), rot=(0, 0, 180 if flip else 0), name=f"{i:02d}.{c.name}")
        x -= a + r
    b.socket("coupler_front", at=(total / 2, 0, CZ))
    b.socket("coupler_rear", at=(-total / 2, 0, CZ), rot=(0, 0, 180))
