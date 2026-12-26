"""Road trucks (V.Truck.*): tractor units, rigid box / flatbed / tanker / mixer / dump trucks, articulated
semi-trailer combinations and road trains.

Every vehicle is an A.Truck.CabChassis (A.Chassis.Truck + P.Cab.Truck.*) plus a P.Body.* or one or more
A.Trailer.* from mvk.assemblies.road - no geometry is made here.
ORIGIN of every vehicle: on the ground, on the centreline, at the middle of the overall length; +X = front.
(Articulated / bent combinations: the tractor points to +X and the origin is the centre of the bounding box
in x AND y.)
All vehicles export the sockets  front / rear (bumper line and tail on the ground), cab_roof, hitch (drawbar
coupling at the tail, 0.85 m above ground) plus the ones named in their docstrings.
"""
from math import radians, degrees, hypot
from mathutils import Matrix, Vector
from mvk.core import vehicle, STD, sock, sockets, coll_bounds, local_matrix
from mvk.assemblies.road import (truck_cab_chassis, truck_cab, body_front_x, default_wheelbase, cab_back_x,
                                 trailer_skeletal, trailer_flatbed, trailer_box, trailer_tank, trailer_tipper,
                                 dolly_converter, TS, TYRE_R, SKELETAL_LOADS, FLATBED_LOADS)
from mvk.parts.road import load_pipes, load_lumber, reefer_unit
from mvk.parts.bodies import body_box, body_flatbed, body_tank, body_mixer, body_dump
from mvk.parts.containers import container_iso, container_tank

FTOP = STD["FRAME_TOP"]
K_Z = STD["FIFTH_WHEEL_Z"]
CABS = ("cabover", "low", "conventional")


def _cab_style(cab, sleeper=False):
    if cab not in CABS:
        raise ValueError(f"cab must be one of {CABS}, not {cab!r}")
    if sleeper and cab != "low":
        return cab + "_sleeper"
    return cab


class _Rig:
    """Builds a vehicle under one root empty in 'front axle' coordinates (x=0 at the front axle, z=0 ground)
    and finally slides the root so that the vehicle origin is at the middle of its length."""

    def __init__(self, b):
        self.b = b
        self.root = b.empty("root")
        self.marks = {}

    def add(self, coll, at=(0, 0, 0), rot=(0, 0, 0), name=None, M=None):
        ob = self.b.add(coll, at=at, rot=rot, name=name, parent=self.root)
        if M is not None:
            ob.matrix_basis = M
        return ob

    def attach(self, coll, to, socket=None, child_socket=None, at=(0, 0, 0), rot=(0, 0, 0), name=None):
        ob = self.b.attach(coll, to=to, socket=socket, child_socket=child_socket, at=at, rot=rot, name=name)
        ob.parent = self.root           # root is still at identity: the matrix is unchanged
        return ob

    def M(self, inst, socket):
        """Matrix of a socket of an instance, in rig space."""
        return local_matrix(inst) @ sockets(inst.instance_collection)[socket]

    def P(self, inst, socket):
        return self.M(inst, socket).translation

    def hitch(self, k, p, heading=0.0, on=None):
        """The k-th trailer joint, at point p (rig space), on the joint `on` of the unit in front.  heading = degrees to
        the RIGHT of the tractor's (the pose of a left turn)."""
        L = (local_matrix(on) if on else Matrix.Identity(4)).inverted() @ _yaw(p, heading)
        return self.b.joint("hitch" + (str(k) if k > 1 else ""), "yaw", at=L.translation, rot=(0, 0, degrees(L.to_euler().z)),
                            parent=on or self.root, min=-75, max=75)

    def mark(self, name, p):
        self.marks[name] = p if isinstance(p, Matrix) else Matrix.Translation(Vector(p))

    def finish(self, center_y=False):
        """Centre the vehicle on its bounding box in x (and in y for bent combinations: a straight vehicle
        stays on its centreline, whatever its mirrors do) and write the marked sockets."""
        mn, mx = coll_bounds(self.b.coll, force=True)
        cy = (mn.y + mx.y) / 2 if center_y else 0.0
        self.mark("front", (mx.x, cy, 0))
        self.mark("rear", (mn.x, cy, 0))
        off = Matrix.Translation((-(mn.x + mx.x) / 2, -cy, 0))
        self.root.matrix_basis = off
        for k, M in self.marks.items():
            M = off @ M
            e = M.to_euler('XYZ')
            self.b.socket(k, at=M.translation, rot=tuple(a * 57.29577951308232 for a in e))


def _base(rig, config, cab, wheelbase=0.0, rear_overhang=0.0, tractor=False, exhaust=True, steer=0.0,
          deflector=0.0):
    cc = truck_cab_chassis(config=config, cab=cab, wheelbase=round(wheelbase, 3), rear_overhang=round(rear_overhang, 3),
                           tractor=tractor, exhaust=exhaust, steer=steer, deflector=round(deflector, 2))
    t = rig.add(cc, name="cab_chassis")
    rig.mark("cab_roof", rig.P(t, "roof"))
    rig.mark("hitch", rig.P(t, "hitch"))
    if tractor:
        rig.mark("fifth_wheel", rig.P(t, "fifth_wheel"))
    return t


def _rigid(rig, config, cab, body_len, axle_from_tail, exhaust=True, steer=0.0):
    """Cab-chassis sized for a body of length body_len whose rear axle / tandem centre lies axle_from_tail
    ahead of the body's rear end.  Returns the instance."""
    xb = body_front_x(cab, exhaust)
    tail = xb - body_len
    wb = -tail - axle_from_tail
    return _base(rig, config, cab, wheelbase=wb, rear_overhang=axle_from_tail, exhaust=exhaust, steer=steer)


# ------------------------------------------------------------------------------------------------
@vehicle("Truck.Tractor", show=[{}, dict(cab="cabover", config="4x2", sleeper=True)])
def truck_tractor(b, cab="conventional", config="6x4", sleeper=False, steer=0.0, deflector=0.0):
    """Bobtail tractor unit (prime mover) for semi-trailers: A.Truck.CabChassis(tractor=True).
    Default = North-American 6x4 conventional day cab (Kenworth T800 / Freightliner class: 7.3 m long,
    wheelbase 4.7 m); cab='cabover', config='4x2', sleeper=True = European 4x2 sleeper tractor (6.2 m,
    wheelbase 3.7 m, fifth wheel 0.6 m ahead of the drive axle = 4.55 m behind the bumper).
    ORIGIN: ground, centreline, middle of the overall length.
    Size: 7.28 x 2.55 x 3.87 (conventional 6x4), 6.21 x 2.8 (over mirrors) x 3.07 (cabover 4x2 sleeper).
    Params: cab 'conventional' | 'cabover' | 'low'; config '4x2' | '6x4'; sleeper; steer (deg, + left);
    deflector (height of a roof air deflector, cabover only; 0 = none, 0.8 suits a 4 m trailer).
    Sockets: fifth_wheel (kingpin point: put an A.Trailer.* origin here), hitch, front, rear, cab_roof."""
    if config == "8x4":
        raise ValueError("tractor config is '4x2' or '6x4'")
    rig = _Rig(b)
    _base(rig, config, _cab_style(cab, sleeper), tractor=True, steer=steer, deflector=deflector)
    rig.finish()


@vehicle("Truck.Box", show=[{}, dict(config="6x4", cab="conventional", length=7.8, reefer=True)])
def truck_box(b, config="4x2", cab="cabover", length=7.2, height=2.6, reefer=False, steer=0.0):
    """Rigid box truck (dry van / reefer distribution truck, 18 t 4x2 or 26 t 6x4): cab-chassis + P.Body.Box
    (+ P.Reefer.Unit).
    ORIGIN: ground, centreline, middle of the overall length.
    Size (default): 9.8 x 2.55 (2.8 over mirrors) x 3.62 (box roof; exhaust stack 3.66).
    Params: config '4x2' | '6x4'; cab 'cabover' | 'conventional' | 'low'; length / height of the box body;
    reefer (refrigeration unit on the box nose, above the cab roof line: needs height >= 2.5); steer.
    Sockets: load (cargo floor centre), top (roof centre), rear_sill (door sill), hitch, front, rear,
    cab_roof."""
    rig = _Rig(b)
    cs = _cab_style(cab)
    t = _rigid(rig, config, cs, length, length * (0.40 if config == "4x2" else 0.36), steer=steer)
    body = body_box(length=length, height=height)
    bi = rig.attach(body, to=t, socket="body", child_socket="front", name="body")
    if reefer:      # P.Reefer.Unit on the box nose, above the cab (P.Body.Box's own unit hangs too low for a rigid)
        f = rig.P(bi, "front")
        rig.add(reefer_unit(height=round(min(1.0, height - 1.5), 2)), at=(f.x, 0, f.z + height - 0.12),
                name="reefer_unit")
    rig.mark("load", rig.P(bi, "floor"))
    rig.mark("top", rig.P(bi, "top"))
    rig.mark("rear_sill", rig.P(bi, "rear_sill"))
    rig.finish()


@vehicle("Truck.Flatbed", show=[{}, dict(cab="conventional", config="4x2", length=6.2, stakes=True, load="none"),
                                dict(load="20")])
def truck_flatbed(b, config="6x4", cab="cabover", length=7.6, stakes=False, load="lumber", steer=0.0):
    """Rigid flatbed (platform / dropside) truck: cab-chassis + P.Body.Flatbed with headboard, optional load.
    ORIGIN: ground, centreline, middle of the overall length.
    Size (default): 10.2 x 2.55 (2.8 over mirrors) x 3.66 (stack; cab roof 3.07); deck 1.30 m above ground.
    Params: config '4x2' | '6x4' | '8x4'; cab; length (deck); stakes (0.8 m stake sides); load 'none' |
    'lumber' (P.Load.Lumber) | 'pipes' (P.Load.Pipes) | '20' (one 20 ft P.Container.ISO, deck >= 6.2) |
    '20tank' (P.Container.Tank); steer.
    Sockets: load (deck centre top), hitch, front, rear, cab_roof."""
    if load not in ("none", "lumber", "pipes", "20", "20tank"):
        raise ValueError("load must be 'none', 'lumber', 'pipes', '20' or '20tank'")
    rig = _Rig(b)
    t = _rigid(rig, config, _cab_style(cab), length, length * (0.40 if config == "4x2" else 0.34), steer=steer)
    cont = load in ("20", "20tank")
    body = body_flatbed(length=length, stakes=stakes, containers=cont)
    bi = rig.attach(body, to=t, socket="body", child_socket="front", name="body")
    deck = rig.P(bi, "deck")
    if cont:
        if "cont20" not in sockets(body):
            raise ValueError("deck too short for a 20 ft container (needs length >= 6.2)")
        c = container_iso(length=20) if load == "20" else container_tank(length=20)
        rig.add(c, at=rig.P(bi, "cont20"), name="container")
    elif load != "none":
        usable = length - 0.5
        w = 2.3 if stakes else 2.4
        ld = load_lumber(length=round(usable, 2), width=w, tiers=2) if load == "lumber" else \
            load_pipes(length=round(usable, 2), width=w)
        rig.add(ld, at=(deck.x - 0.08, 0, deck.z), name="load")
    rig.mark("load", deck)
    rig.finish()


@vehicle("Truck.Tanker", show=[{}, dict(cab="cabover", config="8x4", length=7.6, section="ellipse", d=2.5)])
def truck_tanker(b, config="6x4", cab="conventional", length=6.2, d=2.2, section="round", steer=0.0):
    """Rigid road tanker (fuel / water / milk; 15-20 m3): cab-chassis + P.Body.Tank.
    ORIGIN: ground, centreline, middle of the overall length.
    Size (default, conventional 6x4): 9.9 x 2.55 x 3.93 (tank handrail; shell top 3.46).
    Params: config '4x2' | '6x4' | '8x4'; cab; length, d, section ('round' | 'ellipse') of the barrel; steer.
    Sockets: top (shell top centre: filling), outlet (rear cabinet, right side), hitch, front, rear, cab_roof."""
    rig = _Rig(b)
    t = _rigid(rig, config, _cab_style(cab), length, length * (0.40 if config == "4x2" else 0.34), steer=steer)
    body = body_tank(length=length, d=d, section=section, compartments=max(1, int(round(length / 2.2))))
    bi = rig.attach(body, to=t, socket="body", child_socket="front", name="body")
    rig.mark("top", rig.P(bi, "top"))
    rig.mark("outlet", rig.P(bi, "outlet"))
    rig.finish()


@vehicle("Truck.Mixer", show=[{}, dict(config="6x4", cab="conventional")])
def truck_mixer(b, config="8x4", cab="low", drum_tilt=13.0, steer=0.0):
    """Concrete transit mixer (8-9 m3 drum): cab-chassis + P.Body.Mixer.  Default = European 8x4 with the
    low-roof cab; config='6x4', cab='conventional' gives the North-American bonneted rear-discharge mixer.
    ORIGIN: ground, centreline, middle of the overall length.
    Size (default): 8.7 x 2.55 x 3.92 (charge hopper); wheelbase 5.1 m (1.9 + 2.5 + 1.35).
    Params: config '8x4' | '6x4'; cab 'low' | 'cabover' | 'conventional'; drum_tilt (drum axis, deg); steer.
    RIG: drum (roll, no limits).
    Sockets: hopper (charge hopper mouth: load concrete here), chute (tip of the discharge chute),
    drum_mouth, hitch, front, rear, cab_roof."""
    if config == "4x2":
        raise ValueError("mixer config is '6x4' or '8x4'")
    rig = _Rig(b)
    body = body_mixer(tilt=drum_tilt)
    blen = sock(body, "front").x - sock(body, "rear").x
    t = _rigid(rig, config, _cab_style(cab), blen, 1.36, steer=steer)
    bi = rig.attach(body, to=t, socket="body", child_socket="front", name="body")
    for k in ("hopper", "chute", "drum_mouth"):
        rig.mark(k, rig.P(bi, k))
    rig.finish()


@vehicle("Truck.Dump", show=[{}, dict(tilt=45, load=0.0), dict(config="8x4", cab="low", load=0.0)])
def truck_dump(b, config="6x4", cab="conventional", length=0.0, height=1.4, tilt=0.0, load=0.7, steer=0.0):
    """Rigid tipper / dump truck: cab-chassis + P.Body.Dump (telescopic front hoist, cab protector) with an
    optional P.Load.Heap.  Default = North-American 6x4 conventional dump truck; config='8x4', cab='low' is
    the European four-axle tipper.
    ORIGIN: ground, centreline, middle of the overall length.
    Size (default): 8.6 x 2.55 x 3.87 (stacks; body top 3.0); 8x4 low cab: 8.7 x 2.65 x 3.1.
    Params: config '6x4' | '8x4' | '4x2'; cab; length (tray; 0 = 4.9 / 5.4 / 6.4 for conventional / cabover
    6x4 / 8x4); height (tray sides above the frame); tilt (0..50 deg); load (0..1 fill, drawn while
    tilt < 8); steer.
    RIG: tilt (0..50), heap.
    Sockets: load (tray floor centre, follows the tilt), hinge, top, hitch, front, rear, cab_roof."""
    rig = _Rig(b)
    cs = _cab_style(cab)
    conv = cs.startswith("conventional")
    if length <= 0:
        length = 6.4 if config == "8x4" else (4.9 if conv else 5.4) if config == "6x4" else 4.4
    t = _rigid(rig, config, cs, length, 1.36 if config != "4x2" else 1.05, exhaust=False, steer=steer)
    roof = sock(truck_cab(cs), "roof").z
    if conv:
        canopy, hb = 0.5, max(0.2, roof + 0.1 - height)
    elif cs == "low":
        canopy, hb = 0.9, max(0.2, roof + 0.34 - height)          # clears the amber beacon bar
    else:
        # full-height cabover: canopy underside 0.12 above the roof; 0.75 long = as far over the roof edge as
        # its gussets can go without cutting the air-intake snorkel behind the cab's rear wall
        canopy, hb = 0.75, max(0.2, roof + 0.17 - height)
    body = body_dump(length=length, width=2.5, height=height, tilt=tilt, canopy=canopy, headboard=round(hb, 2),
                     load=load)
    bi = rig.attach(body, to=t, socket="body", child_socket="front", name="body")
    rig.mark("load", rig.M(bi, "load"))
    rig.mark("hinge", rig.P(bi, "hinge"))
    rig.mark("top", rig.P(bi, "top"))
    rig.finish()


# ------------------------------------------------------------------------------------------------
TRAILERS = ("container", "box", "reefer", "tank", "flatbed", "tipper")


def _trailer(kind, load, axles, coupled=True, tilt=0.0, singles=True, us=False, tag="", tint=0):
    """A.Trailer.* collection for an articulated combination (us=True: 13 ft 6 in box instead of 4.0 m)."""
    if kind == "container":
        ld = "40" if load == "default" else load
        if ld not in SKELETAL_LOADS:
            raise ValueError(f"container load must be one of {SKELETAL_LOADS}")
        short = ld in ("20", "20tank")           # a single 20 ft box rides a 20 ft tandem chassis
        return trailer_skeletal(length=20 if short else 40, axles=2 if short else axles, load=ld, coupled=coupled, tint=tint)
    if kind in ("box", "reefer"):
        return trailer_box(axles=axles, reefer=kind == "reefer", coupled=coupled, singles=singles,
                           height=2.7 if us else 2.59)
    if kind == "tank":
        return trailer_tank(axles=axles, coupled=coupled, singles=singles)
    if kind == "flatbed":
        ld = "lumber" if load == "default" else load
        if ld not in FLATBED_LOADS:
            raise ValueError(f"flatbed load must be one of {FLATBED_LOADS}")
        return trailer_flatbed(axles=axles, load=ld, coupled=coupled, singles=singles)
    if kind == "tipper":
        fill = {"default": 0.8, "full": 1.0, "half": 0.5, "none": 0.0}.get(load)
        if fill is None:
            raise ValueError("tipper load must be 'default', 'full', 'half' or 'none'")
        return trailer_tipper(axles=axles, tilt=tilt, load=fill if tilt < 8 else 0.0, coupled=coupled, tag=tag)
    raise ValueError(f"trailer must be one of {TRAILERS}")


def _yaw(F, heading):
    """Matrix of a unit pivoted at point F whose heading is `heading` degrees to the RIGHT of the tractor's
    (the unit trails to the left: the pose of a left turn)."""
    return Matrix.Translation(F) @ Matrix.Rotation(radians(-heading), 4, 'Z')


def _points(coll, M=None):
    """Every mesh vertex of an item (through nested instances), transformed by M."""
    M = Matrix.Identity(4) if M is None else M
    for ob in coll.objects:
        L = M @ local_matrix(ob)
        if ob.type == 'MESH':
            for v in ob.data.vertices:
                yield L @ v.co
        elif ob.instance_type == 'COLLECTION' and ob.instance_collection:
            yield from _points(ob.instance_collection, L)


def _swing_check(t, tr, what):
    """Coupling clearance: (front swing radius of trailer collection tr about its kingpin, distance from the
    fifth wheel of tractor instance t to the nearest thing on it above coupling height: the cab's rear wall
    plane or any vertex of cab / stack / deflector).  Prints a 'MVK: WARN' line when the trailer's front
    corners would sweep through the tractor (less than 0.08 m to spare)."""
    swing = max((hypot(p.x, p.y) for p in _points(tr) if p.x > 0.0), default=0.0)
    cc = t.instance_collection
    kx = sock(cc, "fifth_wheel").x
    clear = sock(cc, "cab_back").x - kx
    for p in _points(cc):
        if p.z > K_Z + 0.08 and p.x > kx:
            clear = min(clear, hypot(p.x - kx, p.y))
    if swing + 0.08 > clear:
        print("MVK: WARN %s: trailer front swing radius %.2f does not clear the tractor (%.2f from the fifth "
              "wheel)" % (what, swing, clear))
    return swing, clear


@vehicle("Truck.Articulated", show=[{}, dict(trailer="tipper", cab="conventional", tilt=40),
                                    dict(trailer="tank", cab="conventional", sleeper=True)])
def truck_articulated(b, trailer="container", cab="cabover", load="default", config="auto", sleeper=True,
                      axles=0, articulation=0.0, tilt=0.0, steer=0.0, deflector=True, tint=0):
    """Articulated lorry / semi-trailer combination: tractor unit (A.Truck.CabChassis, tractor=True) with an
    A.Trailer.* coupled kingpin-to-fifth-wheel.  cab='cabover' gives the European 4x2 sleeper tractor with
    roof deflector + tri-axle super-single trailer (16.5 m, 4.0 m high), cab='conventional' the
    North-American 6x4 tractor + tandem trailer (18-wheeler).
    ORIGIN: ground, tractor centreline, middle of the overall length; when articulated: centre of the
    bounding box in x and y, the tractor still pointing to +X.
    Size (cabover; lengths run from the cab's sun visor, 0.09 ahead of the bumper, to the underrun bar):
    container 16.39 x 2.55 (2.8 mirrors) x 3.84 (40 ft box; 4.15 high-cube); box / reefer 16.64 x 4.00;
    flatbed 16.66; tank 14.69 x 3.92; tipper 12.89.  Conventional day cab: box 17.45 x 4.11, container
    17.20, tank 15.51, tipper 13.70 (sleeper: + 1.5).
    Params:
      trailer 'container' (skeletal chassis) | 'box' | 'reefer' | 'tank' | 'flatbed' | 'tipper';
      cab 'cabover' | 'conventional' | 'low'; sleeper;
      load: 'default', 'none', or - container: '40' | '40hc' | '40reefer' | '2x20' | '20' | '20tank';
            flatbed: '40' | '2x20' | '20' | 'pipes' | 'lumber'; tipper: 'full' | 'half';
      config 'auto' (4x2 cabover, 6x4 conventional) | '4x2' | '6x4'; axles (trailer axles 2 | 3; 0 = 3 behind
      a cabover, 2 behind a conventional);
      articulation (deg) = how far the tractor has turned LEFT relative to the trailer: + is the pose of a
      left turn (trailer tail swings to +Y, the inside of the turn), so it has the same sign as steer; a
      natural pairing is articulation = 1.2 .. 1.5 x steer;
      tilt (tipper tray angle); steer (front wheels, deg, + left);
      deflector (True = P.Deflector.Roof on a full-height cabover when a box / reefer / container /
      flatbed trailer with its load stands 0.5 m or more above the cab roof);
      tint (colour of the containers on a skeletal trailer, 0..5: P.Container.Painted).
    RIG: hitch (yaw of the trailer, = -articulation), and for a tipper tilt (0..50), heap.
    Sockets: fifth_wheel (the coupling point), top (trailer top / load centre), rear_hitch (trailer tail,
    0.85 above ground: for a dolly), hitch (tractor), front, rear, cab_roof."""
    if trailer not in TRAILERS:
        raise ValueError(f"trailer must be one of {TRAILERS}")
    conv = cab == "conventional"
    if config == "auto":
        config = "6x4" if conv else "4x2"
    if config not in ("4x2", "6x4"):
        raise ValueError("config must be 'auto', '4x2' or '6x4'")
    if axles <= 0:
        axles = 2 if conv else 3
    tr = _trailer(trailer, load, axles, tilt=tilt, singles=not conv, us=conv, tint=tint)
    cs = _cab_style(cab, sleeper)
    dh = 0.0
    if deflector and cab == "cabover" and trailer in ("box", "reefer", "container", "flatbed"):
        rise = K_Z + coll_bounds(tr)[1].z - (FTOP + sock(truck_cab(cs), "roof").z)
        if rise >= 0.5:
            dh = min(0.9, rise - 0.12)
    rig = _Rig(b)
    t = _base(rig, config, cs, tractor=True, steer=steer, deflector=dh)
    _swing_check(t, tr, b.name)
    ti = b.add(tr, name="trailer", parent=rig.hitch(1, rig.P(t, "fifth_wheel"), articulation))
    S = sockets(tr)
    for k in ("top", "load"):
        if k in S:
            rig.mark("top", rig.M(ti, k))
            break
    rig.mark("rear_hitch", rig.M(ti, "hitch"))
    rig.finish(center_y=abs(articulation) > 1e-6)


@vehicle("Truck.RoadTrain", show=[{}, dict(trailers=2, trailer="tank", bend=8)])
def truck_road_train(b, trailers=3, trailer="tipper", load="default", bend=0.0, snake=0.0, tint=0):
    """Australian-style road train (mine / outback haulage): 6x4 conventional sleeper prime mover pulling
    `trailers` tri-axle semi-trailers, the 2nd and later ones riding on A.Dolly.Converter tandem dollies
    (drawbar eye on the hitch of the trailer in front).  All trailer and dolly axles are low-poly
    P.Axle.Semi.
    ORIGIN: ground, middle of the overall length, on the centreline (bent / snaking train: centre of the
    bounding box in x and y; the prime mover points to +X).
    Size (default, 3 tippers): 38.75 x 2.55 x 3.87; two trailers (A-double) 27.0 m, four 50.5 m.  16 700
    triangles with three tipper trailers (about 4 050 per extra tipper + dolly; 4 container trailers 19 500).
    Params: trailers 1..4; trailer kind as V.Truck.Articulated ('tipper' | 'tank' | 'container' | 'box' |
    'reefer' | 'flatbed'); load (as V.Truck.Articulated);
    bend (deg per trailer, + = the train is in a LEFT turn): every trailer's heading lags the unit in front
    by `bend`, so the train lies on an arc; behind a dolly half of the step is taken at the drawbar eye and
    half at the dolly's fifth wheel;
    snake (deg): additional alternating yaw, trailer 1 +snake, trailer 2 -snake, ... relative to the arc
    (the 'snaking' of a long train); the dollies take the mean heading of their neighbours;
    tint (colour of the first container, the next trailers follow on).
    RIG: hitch (kingpin of trailer 1), hitch2 (drawbar of the first dolly), hitch3 (its fifth wheel), hitch4 ...;
    tippers: tilt, tilt2, tilt3, heap, heap2 ...
    Sockets: fifth_wheel, rear_hitch (tail of the last trailer), hitch, front, rear, cab_roof."""
    n = max(1, min(4, int(trailers)))
    rig = _Rig(b)
    t = _base(rig, "6x4", "conventional_sleeper", tractor=True)
    trs = [_trailer(trailer, load, 3, singles=False, us=True, tag=str(i + 1) if i else "", tint=(tint + i) % 6) for i in range(n)]
    tr = trs[0]
    _swing_check(t, tr, b.name)
    dolly = dolly_converter()
    head = [(k + 1) * bend + (snake if k % 2 == 0 else -snake) for k in range(n)]     # trailer headings
    F = rig.P(t, "fifth_wheel")
    ti = on = None
    for i in range(n):
        if i > 0:
            on = rig.hitch(2 * i, rig.P(ti, "hitch"), (head[i - 1] + head[i]) / 2, on)     # at the tail of the trailer in front
            D = b.add(dolly, name=f"dolly_{i}", at=-sock(dolly, "eye"), parent=on)
            F = rig.P(D, "fifth_wheel")
        on = rig.hitch(2 * i + 1, F, head[i], on)
        ti = b.add(trs[i], name=f"trailer_{i + 1}", parent=on)
    rig.mark("rear_hitch", rig.P(ti, "hitch"))
    rig.finish(center_y=abs(bend) > 1e-6 or abs(snake) > 1e-6)
