"""Road-truck assemblies: rolling truck chassis, cab-chassis, semi-trailers, converter dolly.

Everything here is built from the P.* kit parts (P.Chassis.Truck, P.Axle.Truck, P.Mudguard.Truck, P.Cab.Truck.*,
P.Chassis.Trailer.*, P.Body.*, P.Container.*, ... and the road-specific ones in mvk.parts.road: P.Axle.Trailer,
P.Chassis.Dolly, P.Deflector.Roof, P.Load.Pipes, P.Load.Lumber) plus a little glue geometry.

Origin conventions
  * A.Chassis.Truck / A.Truck.CabChassis: centreline, x=0 at the FRONT AXLE, z=0 on the GROUND (so they can
    be dropped straight into a vehicle; the V.* vehicles re-centre them).
  * A.Trailer.*: the TRAILER ORIGIN of the P.Chassis.Trailer.* parts = the kingpin, z=0 at the underside of
    the upper coupler plate (STD FIFTH_WHEEL_Z above ground), running to -X.  Attach a trailer by its origin to
    the "fifth_wheel" socket of a tractor / dolly.  Every trailer has a "ground" socket (0, 0, -1.25).
  * A.Dolly.Converter: ground, centreline, x=0 under its fifth wheel.

Coupling geometry (EU 96/53/EC figures, used for every combination): nothing on a semi-trailer is further than
TRAILER_SWING = 2.05 m from its kingpin ahead of it, and nothing on a tractor above coupling height is nearer
than CAB_CLEAR = 2.15 m to its fifth wheel, so any A.Trailer.* can articulate behind any tractor.
"""
from math import hypot
from mvk.core import assembly, STD, sock, sockets, dims, coll_bounds, xform
from mvk.parts.chassis import (chassis_truck, fifth_wheel, tank_fuel, box_battery, tank_air, exhaust_stack,
                               underrun_rear, chassis_trailer_skeletal, chassis_trailer_flat, landing_gear)
from mvk.parts.wheels import axle_truck, mudguard_truck, mudguard_top_z
from mvk.parts.cabs import cab_truck_conventional, cab_truck_cabover
from mvk.parts.bodies import body_box, body_tank, body_dump, load_heap
from mvk.parts.containers import container_iso, container_tank
# road-specific parts; load_pipes / load_lumber / chassis_dolly are re-exported for older importers
from mvk.parts.road import (axle_trailer, chassis_dolly, deflector_roof, load_pipes, load_lumber, lamp_bar)

FTOP = STD["FRAME_TOP"]
FW = STD["FRAME_W"]
FH = STD["FRAME_H"]
K_Z = STD["FIFTH_WHEEL_Z"]
TS = STD["TANDEM_SPACING"]
AXLE_Z = STD["ROAD_AXLE_Z"]
TYRE_R = STD["ROAD_TIRE_D"] / 2
FRONT_OVERHANG = 1.4                      # P.Chassis.Truck default: front axle -> nominal frame front
STEER_SPACING = 1.9                       # 8x4: first -> second steer axle
TRAILER_SWING = 2.05                      # max front swing radius of a semi-trailer about its kingpin
CAB_CLEAR = 2.15                          # min distance fifth wheel -> cab wall / anything above coupling height
UNDERRUN = 0.15                           # how far the P.Chassis.Trailer.* underrun bar stands behind the frame tail

CONFIGS = ("4x2", "6x4", "8x4")
CAB_STYLES = ("cabover", "cabover_sleeper", "low", "conventional", "conventional_sleeper")


# ------------------------------------------------------------------------------------------------
# plain helpers (no build): shared with mvk.vehicles.road
# ------------------------------------------------------------------------------------------------
def truck_cab(style="cabover"):
    """The P.Cab.Truck.* collection for a cab style name: 'cabover' (day cab), 'cabover_sleeper',
    'low' (low-roof narrow cabover for mixers / tippers), 'conventional' (bonneted day cab),
    'conventional_sleeper'."""
    if style == "cabover":
        return cab_truck_cabover()
    if style == "cabover_sleeper":
        return cab_truck_cabover(sleeper=0.6)
    if style == "low":
        return cab_truck_cabover(low=True)
    if style == "conventional":
        return cab_truck_conventional()
    if style == "conventional_sleeper":
        return cab_truck_conventional(sleeper=1.5)
    raise ValueError(f"cab style must be one of {CAB_STYLES}, not {style!r}")


def cab_back_x(style="cabover"):
    """x of the rear wall of a cab style (truck origin: x=0 at the front axle)."""
    return sock(truck_cab(style), "back").x


def body_front_x(cab="cabover", exhaust=True):
    """x (truck origin) where a body mounted on A.Chassis.Truck starts: 0.62 m behind the cab wall when a
    vertical exhaust stack stands there (cabovers with exhaust=True), otherwise 0.27 m (clears the cabover's
    air-intake snorkel / the conventional cab's own stacks)."""
    stack = exhaust and not cab.startswith("conventional")
    return cab_back_x(cab) - (0.62 if stack else 0.27)


def default_fifth_wheel_lead(config="6x4", cab="cabover"):
    """How far ahead of the rear axle / tandem centre A.Chassis.Truck puts the fifth wheel when
    fifth_wheel_lead < 0: 0.6 m on a 4x2 cabover tractor (European practice: bumper -> kingpin 4.55 m), 0.3 m
    on tandem-drive and conventional tractors."""
    return 0.6 if (config == "4x2" and not cab.startswith("conventional")) else 0.3


def default_wheelbase(config="6x4", tractor=False, cab="cabover", fifth_wheel_lead=-1.0):
    """Wheelbase (front axle -> rear axle / tandem centre) A.Chassis.Truck uses when wheelbase=0.  Tractors:
    long enough that the cab wall is CAB_CLEAR ahead of the fifth wheel."""
    conv = cab.startswith("conventional")
    half = TS / 2 if config != "4x2" else 0.0
    if not tractor:
        return max({"4x2": 4.8, "6x4": 4.7, "8x4": 5.1}[config], -cab_back_x(cab) + 0.4 + half + TYRE_R)
    lead = fifth_wheel_lead if fifth_wheel_lead >= 0 else default_fifth_wheel_lead(config, cab)
    need = 1.3 if conv else 1.9                                 # clear space cab wall -> first rear tyre
    cb = cab_back_x(cab)
    return round(max({"4x2": 3.7, "6x4": 4.0, "8x4": 5.0}[config], -cb + need + half + TYRE_R,
                     -cb + CAB_CLEAR + lead), 3)


def trailer_axle(singles=False):
    """The P.Axle.Trailer collection the trailers / dollies run on: dual pairs, or super-singles."""
    return axle_trailer(dual=False, w=0.385) if singles else axle_trailer()


def _bogie_offsets(axles):
    return [((axles - 1) / 2 - i) * TS for i in range(axles)]


# ------------------------------------------------------------------------------------------------
# rolling chassis / cab-chassis
# ------------------------------------------------------------------------------------------------
@assembly("Chassis.Truck", show=[{}, dict(config="4x2", tractor=True), dict(config="8x4", cab="low")])
def chassis_truck_rolling(b, config="6x4", wheelbase=0.0, rear_overhang=0.0, tractor=False, cab="cabover",
                          exhaust=True, steer=0.0, fifth_wheel_lead=-1.0):
    """Rolling heavy-truck chassis without cab: P.Chassis.Truck ladder frame (engine, gearbox, prop shaft) on
    P.Axle.Truck steer + drive axles, rear P.Mudguard.Truck, side-mounted P.Tank.Fuel (left), P.Box.Battery +
    P.Tank.Air (right), vertical P.Exhaust.Stack behind the cab (left), and either a P.FifthWheel with a
    catwalk plate and tail lamps (tractor=True) or a P.Underrun.Rear bar (rigid).
    config: '4x2' (steer + single drive), '6x4' (steer + tandem drive), '8x4' (twin steer + tandem drive; the
    second steer axle is STEER_SPACING = 1.9 m behind the first and gets its own mudguards).
    ORIGIN: centreline, x=0 at the FRONT AXLE, z=0 on the GROUND.  +X front.
    Extent: x +0.9 (rail ends; the cab's own bumper covers them) .. -(wheelbase + rear_overhang), y +-1.25
    over the rear tyres, z 0 .. 1.02 frame top (1.25 fifth wheel, 1.13 mudguards, 3.62 exhaust stack tip).
    Params:
      config; wheelbase (front axle -> rear axle or tandem centre; 0 = default_wheelbase(): tractor 3.7 /
      4.04, rigid 4.8 / 4.7 / 5.1 for a cabover, longer for conventional cabs); rear_overhang (rear axle /
      tandem centre -> frame tail; 0 = 0.9 / 1.45 tractor, 2.2 / 1.9 rigid); tractor (fifth wheel instead of
      underrun bar); cab = the cab style the chassis is dressed for (see truck_cab(); the cab itself is NOT
      included: attach it to the 'cab' socket.  Conventional cabs bring their own stacks and saddle tanks, so
      the chassis then carries none); exhaust (False = no vertical stack, e.g. under a tipper's cab
      protector.  On a tractor the stack is also left off when it would stand inside the trailer's swing
      circle, i.e. nearer than CAB_CLEAR + 0.05 to the fifth wheel: behind a sleeper cabover - such tractors
      have under-frame exhausts); steer = steering angle in degrees (+ left); fifth_wheel_lead (tractor:
      fifth wheel ahead of the rear axle / tandem centre; < 0 = default_fifth_wheel_lead(): 0.6 for a 4x2
      cabover, else 0.3).
    Sockets: cab (frame top over the front axle: origin of a P.Cab.Truck.*), body (frame top where a body's
    front goes: 0.62 behind the cab wall with a stack, else 0.27), fifth_wheel (kingpin point on top of the
    fifth wheel, STD FIFTH_WHEEL_Z; tractor only), rear (frame tail at frame top), hitch (drawbar coupling at
    the frame tail, 0.85 above ground), axle_rear (rear axle / tandem centre at axle height), front (nominal
    bumper line at frame top)."""
    if config not in CONFIGS:
        raise ValueError(f"config must be one of {CONFIGS}")
    conv = cab.startswith("conventional")
    if conv and config == "8x4":
        raise ValueError("8x4 needs a cabover cab (the conventional cab's saddle tanks sit where the second "
                         "steer axle goes)")
    tandem = config != "4x2"
    half = TS / 2 if tandem else 0.0
    cb = cab_back_x(cab)
    lead = fifth_wheel_lead if fifth_wheel_lead >= 0 else default_fifth_wheel_lead(config, cab)
    if wheelbase <= 0:
        wheelbase = default_wheelbase(config, tractor, cab, lead)
    if rear_overhang <= 0:
        rear_overhang = (half + 0.78 if tandem else 0.9) if tractor else (1.9 if tandem else 2.2)
    rear_overhang = max(0.62, rear_overhang)
    length = FRONT_OVERHANG + wheelbase + rear_overhang
    ch = chassis_truck(length=length, front_overhang=FRONT_OVERHANG, wheelbase=wheelbase,
                       rear_axles=2 if tandem else 1, cab_back=cb - 0.02)
    fr = b.add(ch, at=(0, 0, FTOP), name="frame")
    S = sockets(ch)
    # axles
    b.attach(axle_truck(dual=False, drive=False, steer=True, steer_angle=steer), to=fr, socket="axle_front",
             name="axle_steer_1")
    if config == "8x4":
        b.attach(axle_truck(dual=False, drive=False, steer=True, steer_angle=round(steer * 0.65, 2)), to=fr,
                 socket="axle_front", at=(-STEER_SPACING, 0, 0), name="axle_steer_2")
        b.attach(mudguard_truck(dual=False), to=fr, socket="axle_front", at=(-STEER_SPACING, 0, 0),
                 name="guard_steer_2")
    b.attach(axle_truck(), to=fr, socket="axle_rear_1", name="axle_drive_1")
    if tandem:
        b.attach(axle_truck(), to=fr, socket="axle_rear_2", name="axle_drive_2")
    b.attach(mudguard_truck(tandem=tandem), to=fr, socket="axle_rear", name="guard_rear")
    x_rear_tyre = S["axle_rear_1"].translation.x + TYRE_R       # front of the first rear tyre
    # frame-side equipment (cabovers only: the conventional cab has saddle tanks and stacks of its own)
    stack = exhaust and not conv
    kpx = S["axle_rear"].translation.x + lead                    # fifth wheel / kingpin x (tractor)
    if stack and tractor:                                       # keep the trailer's swing circle clear
        e = S["exhaust_l"].translation
        stack = hypot(e.x - 0.20 - kpx, e.y + 0.05) >= CAB_CLEAR + 0.05
    if stack:
        b.attach(exhaust_stack(), to=fr, socket="exhaust_l", name="exhaust")
    if not conv:
        if config == "8x4":
            hi = -STEER_SPACING - TYRE_R - 0.10
        else:
            hi = min(-TYRE_R - 0.10, cb - (0.57 if stack else 0.10))
        lo = x_rear_tyre + 0.10
        room = hi - lo
        if room >= 0.75:
            tl = min(1.5 if tractor else 1.2, room)
            ty, tz = S["tank_l"].translation.y, FTOP + S["tank_l"].translation.z
            b.add(tank_fuel(length=round(tl, 2)), at=(hi - tl / 2, ty, tz), name="tank_fuel")
            b.add(box_battery(), at=(hi - 0.38, -ty, tz), scale=(1, -1, 1), name="battery")
            if room >= 0.76 + 0.1 + 0.9:
                b.add(tank_air(), at=(hi - 0.76 - 0.1 - 0.45, -ty, tz), scale=(1, -1, 1), name="air_tanks")
    tail = S["rear"].translation.x
    xr = S["axle_rear"].translation.x
    if tractor:
        fwc = fifth_wheel()
        b.add(fwc, at=(kpx, 0, FTOP), name="fifth_wheel")
        kp = sock(fwc, "kingpin")
        kp.x += kpx
        b.socket("fifth_wheel", at=(kp.x, 0, FTOP + kp.z))
        m = b.buf()
        # catwalk plate on the rails between the cab and the fifth wheel, tail lamp bar
        c1 = cb - (0.80 if stack else 0.30)
        c0 = kp.x + 0.62
        if c1 - c0 > 0.35:
            m.box((c1 - c0, FW + 0.24, 0.03), at=((c0 + c1) / 2, 0, FTOP), origin='b', mat="dark")
        lamp_bar(m, tail - 0.03, FTOP - 0.19)
        b.commit("dress", m)
    else:
        b.attach(underrun_rear(), to=fr, socket="rear", name="underrun")
    b.socket("cab", at=(0, 0, FTOP))
    b.socket("body", at=(body_front_x(cab, stack), 0, FTOP))
    b.socket("rear", at=(tail, 0, FTOP))
    b.socket("hitch", at=(tail, 0, 0.85))
    b.socket("axle_rear", at=(xr, 0, AXLE_Z))
    b.socket("front", at=(FRONT_OVERHANG, 0, FTOP))


@assembly("Truck.CabChassis", show=[{}, dict(config="6x4", cab="conventional", tractor=True),
                                    dict(config="8x4", cab="low")])
def truck_cab_chassis(b, config="4x2", cab="cabover", wheelbase=0.0, rear_overhang=0.0, tractor=False,
                      exhaust=True, steer=0.0, fifth_wheel_lead=-1.0, deflector=0.0):
    """Driveable cab-chassis: A.Chassis.Truck + the matching P.Cab.Truck.* on its 'cab' socket.  The base of
    every rigid truck (add a body at 'body') and of every tractor unit (tractor=True).
    ORIGIN: centreline, x=0 at the FRONT AXLE, z=0 on the GROUND.
    Extent: x +1.45 cabover / +1.06 conventional (bumper) .. -(wheelbase + rear_overhang), y +-1.25 (mirrors
    +-1.40 cabover), z 0 .. 3.07 cabover roof / 2.67 low cab / 2.96 conventional (3.87 its stacks; 3.62 the
    chassis stack of a cabover; roof + deflector).
    Params: as A.Chassis.Truck (config '4x2' | '6x4' | '8x4', cab style, wheelbase, rear_overhang, tractor,
    exhaust, steer, fifth_wheel_lead) plus deflector = height of a P.Deflector.Roof air deflector on the
    rear of the cab roof (0 = none; cabover cabs only).
    Sockets: cab, body, rear, hitch, axle_rear, front, fifth_wheel (tractor only) - passed through from
    A.Chassis.Truck - plus cab_back (cab rear wall at frame top) and roof (cab roof centre)."""
    ch = chassis_truck_rolling(config=config, wheelbase=wheelbase, rear_overhang=rear_overhang, tractor=tractor,
                               cab=cab, exhaust=exhaust, steer=steer, fifth_wheel_lead=fifth_wheel_lead)
    c = b.add(ch, name="chassis")
    cabc = truck_cab(cab)
    b.attach(cabc, to=c, socket="cab", name="cab")
    for k, M in sockets(ch).items():
        b.socket(k, at=M.translation)
    o = sock(ch, "cab")
    back, roof = o + sock(cabc, "back"), o + sock(cabc, "roof")
    if deflector > 0:
        if cab.startswith("conventional"):
            raise ValueError("deflector: cabover cabs only")
        width = 2.1 if cab != "low" else 1.95
        b.add(deflector_roof(width=width, height=round(deflector, 2)), at=(back.x + 0.04, 0, roof.z),
              name="deflector")
    b.socket("cab_back", at=back)
    b.socket("roof", at=roof)


# ------------------------------------------------------------------------------------------------
# semi-trailers
# ------------------------------------------------------------------------------------------------
def _running_gear(b, fr, axles=3, singles=False, coupled=True, guards=True, landing=True):
    """Trailer axles (low-poly P.Axle.Trailer) + mudguards about the frame's 'bogie' socket, landing gear."""
    axles = max(1, min(3, int(axles)))
    ax = trailer_axle(singles)
    for i, dx in enumerate(_bogie_offsets(axles)):
        b.attach(ax, to=fr, socket="bogie", at=(dx, 0, 0), name=f"axle_{i + 1}")
    if guards:
        if singles:
            g = mudguard_truck(tandem=axles > 1, dual=False, w=0.385, spacing=TS * max(1, axles - 1))
        else:
            g = mudguard_truck(tandem=axles > 1, spacing=TS * max(1, axles - 1))
        b.attach(g, to=fr, socket="bogie", name="guards")
    if landing:
        b.attach(landing_gear(extended=not coupled), to=fr, socket="landing", name="landing_gear")


def _trailer_sockets(b, ch):
    S = sockets(ch)
    b.socket("kingpin", at=(0, 0, 0))
    b.socket("ground", at=(0, 0, -K_Z))
    b.socket("bogie", at=S["bogie"].translation)
    b.socket("rear", at=S["rear"].translation)
    b.socket("hitch", at=(S["rear"].translation.x - UNDERRUN, 0, 0.85 - K_Z))


def _side_guards(m, x0, x1, z_top, y=STD["ROAD_W"] / 2 - 0.06):
    """Side under-run rails (two bars on three posts each side) hung from a body between x1 < x0."""
    if x0 - x1 < 1.0:
        return
    for s in (1, -1):
        for z in (0.80 - K_Z, 0.50 - K_Z):
            m.box((x0 - x1, 0.04, 0.10), at=((x0 + x1) / 2, s * y, z), mat="metal")
        for x in (x0 - 0.25, (x0 + x1) / 2, x1 + 0.25):
            m.box((0.06, 0.04, z_top - (0.45 - K_Z)), at=(x, s * (y - 0.04), (z_top + 0.45 - K_Z) / 2), mat="body")


SKELETAL_LOADS = ("none", "40", "40hc", "40reefer", "2x20", "20", "20tank")


@assembly("Trailer.Skeletal", show=[dict(coupled=False), dict(load="2x20", coupled=False),
                                    dict(length=20, load="20tank", coupled=False)])
def trailer_skeletal(b, length=40, axles=2, load="none", coupled=True):
    """Skeletal container-chassis semi-trailer: P.Chassis.Trailer.Skeletal on a tandem / tridem of
    P.Axle.Trailer + P.LandingGear, optionally carrying P.Container.ISO / P.Container.Tank boxes.
    length 40 (ft): 12.4 m chassis.  A single 40 ft box rides the gooseneck chassis (seat 1.25 m above ground,
    box top 3.84 / 4.15 high-cube); for '2x20' / '20' / '20tank' the straight combo chassis is used (seat
    1.40).  length 20: 6.5 m chassis for one 20 ft box.
    ORIGIN: trailer origin = kingpin, z=0 at the coupler plate underside (STD FIFTH_WHEEL_Z above ground).
    Extent: x +0.8 .. -11.75 (40 ft) / +0.5 .. -6.15 (20 ft), y +-1.25, z -1.25 (ground) .. +2.59 (40 ft box).
    The tandem centre is 2.0 m (tridem 3.2 m) ahead of the frame tail.
    Params: length 40 | 20; axles 2 | 3; load: 'none' | '40' | '40hc' | '40reefer' | '2x20' | '20' (one 20 ft
    at the rear) | '20tank' (one tank container at the rear); coupled (False = landing legs down on the
    ground, True = retracted).
    Sockets: kingpin, ground, bogie, rear (frame tail), hitch (underrun bar, 0.85 above ground: towing eye
    of a dolly), deck / deck_rear (front / rear end
    of the container bay at seat height), top (top centre of the load, or the bay centre when empty)."""
    if load not in SKELETAL_LOADS:
        raise ValueError(f"load must be one of {SKELETAL_LOADS}")
    if length not in (20, 40):
        raise ValueError("length must be 20 or 40 (ft)")
    if length == 20:
        if load not in ("none", "20", "20tank"):
            raise ValueError("a 20 ft chassis carries 'none', '20' or '20tank'")
        ch = chassis_trailer_skeletal(length=6.5, kingpin_setback=0.5, rear_overhang=1.9 if axles < 3 else 2.3)
    else:
        goose = load in ("none", "40", "40hc", "40reefer")
        ch = chassis_trailer_skeletal(gooseneck=goose, rear_overhang=2.0 if axles < 3 else 3.2)
    fr = b.add(ch, name="chassis")
    _running_gear(b, fr, axles=axles, coupled=coupled, guards=False)
    top = None
    if load in ("40", "40hc", "40reefer"):
        c = container_iso(length=40, high_cube=load != "40", style="reefer" if load == "40reefer" else "dry")
        # the reefer's machinery face is its +X end: it faces the tractor, as in reality
        i = b.attach(c, to=fr, socket="deck", child_socket="front", name="container")
        top = i.matrix_basis @ sock(c, "top")
    elif load == "2x20":
        c = container_iso(length=20)
        b.attach(c, to=fr, socket="deck", child_socket="front", name="container_front")
        b.attach(c, to=fr, socket="deck_rear", child_socket="rear", name="container_rear")
        top = (sock(ch, "deck") + sock(ch, "deck_rear")) / 2 + sock(c, "top")
    elif load in ("20", "20tank"):
        c = container_iso(length=20) if load == "20" else container_tank(length=20)
        i = b.attach(c, to=fr, socket="deck_rear", child_socket="rear", name="container")
        top = i.matrix_basis @ sock(c, "top")
    # mud flaps behind the last axle (container chassis run without full guards)
    m = b.buf()
    xb = sock(ch, "bogie")
    xl = xb.x + _bogie_offsets(axles)[-1] - TYRE_R - 0.12
    for s in (1, -1):
        m.box((0.02, 0.62, 0.42), at=(xl, s * 0.94, xb.z + 0.10), mat="dark")
        m.box((0.05, 0.56, 0.05), at=(xl, s * 0.70, xb.z + 0.33), mat="body")
    b.commit("flaps", m)
    _trailer_sockets(b, ch)
    b.socket("deck", at=sock(ch, "deck"))
    b.socket("deck_rear", at=sock(ch, "deck_rear"))
    b.socket("top", at=top if top is not None else (sock(ch, "deck") + sock(ch, "deck_rear")) / 2)


FLATBED_LOADS = ("none", "40", "2x20", "20", "pipes", "lumber")


@assembly("Trailer.Flatbed", show=[dict(coupled=False), dict(load="pipes", coupled=False)])
def trailer_flatbed(b, length=13.6, axles=3, load="none", coupled=True, singles=True):
    """Flatbed (platform) semi-trailer: P.Chassis.Trailer.Flat (plank deck, raves, headboard, side guards) on
    a tridem / tandem with P.Mudguard.Truck and P.LandingGear; optional load on the deck.
    ORIGIN: trailer origin = kingpin, z=0 at the coupler plate underside (STD FIFTH_WHEEL_Z above ground).
    Extent: x +1.58 (headboard: front swing radius 2.03) .. 1.58-length (underrun bar; -12.02 = EU 12 m
    kingpin-to-rear), y +-1.28, z -1.25 (ground) .. +0.20 deck (1.45 above ground), headboard +1.40.
    Params: length = OVERALL length, headboard face to underrun bar (13.6 EU; the deck is 0.31 shorter);
    axles 2 | 3; load: 'none' | '40' | '2x20' | '20' (ISO boxes) | 'pipes' (P.Load.Pipes) | 'lumber'
    (P.Load.Lumber); coupled (landing legs up); singles (super-single tyres instead of duals).
    Sockets: kingpin, ground, bogie, rear, hitch, deck (front-centre of the deck top), deck_rear, load (deck
    centre top)."""
    if load not in FLATBED_LOADS:
        raise ValueError(f"load must be one of {FLATBED_LOADS}")
    deck_l = length - 0.16 - UNDERRUN                # the headboard stands 0.16 ahead of the deck front
    ch = chassis_trailer_flat(length=round(deck_l, 3), kingpin_setback=1.42,
                              rear_overhang=min(4.2 if axles >= 3 else 3.3, deck_l * 0.33))
    fr = b.add(ch, name="chassis")
    _running_gear(b, fr, axles=axles, singles=singles, coupled=coupled)
    d0, d1 = sock(ch, "deck"), sock(ch, "deck_rear")
    mid = (d0 + d1) / 2
    usable = d0.x - d1.x
    if load in ("40", "2x20", "20"):
        if load == "40":
            c = container_iso(length=40)
            b.add(c, at=mid, name="container")
        elif load == "2x20":
            c = container_iso(length=20)
            g = dims(c).x / 2 + 0.04
            b.add(c, at=(mid.x + g, 0, mid.z), name="container_front")
            b.add(c, at=(mid.x - g, 0, mid.z), name="container_rear")
        else:
            c = container_iso(length=20)
            b.add(c, at=(sock(ch, "bogie").x + 1.0, 0, mid.z), name="container")
    elif load == "pipes":
        b.add(load_pipes(length=min(12.0, usable - 0.8)), at=mid, name="load")
    elif load == "lumber":
        b.add(load_lumber(length=min(12.0, usable - 0.8)), at=mid, name="load")
    _trailer_sockets(b, ch)
    b.socket("deck", at=d0)
    b.socket("deck_rear", at=d1)
    b.socket("load", at=mid)


@assembly("Trailer.Box", show=[dict(coupled=False), dict(reefer=True, coupled=False)])
def trailer_box(b, length=13.6, axles=3, reefer=False, coupled=True, singles=True, height=2.59):
    """Box van (dry freight / curtain-less) or reefer semi-trailer: bare P.Chassis.Trailer.Flat(deck=False)
    frame carrying a P.Body.Box, tridem / tandem with mudguards, landing gear and side under-run rails.
    ORIGIN: trailer origin = kingpin, z=0 at the coupler plate underside (STD FIFTH_WHEEL_Z above ground).
    Extent: x +1.6 (front swing radius 2.05) .. 1.6-length (-12.0 = EU kingpin-to-rear; the underrun bar is
    flush with the doors), y +-1.275, z -1.25 (ground) .. 0.16 + height (2.75 = 4.0 m above ground).
    reefer=True: the body is 0.25 shorter and starts at +1.35, so that its 0.45 m nose unit (front at +1.80,
    1.9 wide) stays inside the same swing circle.
    Params: length (overall body length incl. a reefer unit's overhang: 13.6 EU / 16.15 = 53 ft US); axles
    2 | 3; reefer (nose refrigeration unit); coupled; singles (super-single tyres); height (body height
    incl. floor: 2.59 = 4.0 m overall EU, 2.7 = 4.11 m / 13 ft 6 in US).
    Sockets: kingpin, ground, bogie, rear, hitch, top (roof centre), rear_sill (door sill centre)."""
    setback = 1.35 if reefer else 1.6
    blen = round(length - (0.25 if reefer else 0.0), 3)
    ch = chassis_trailer_flat(length=round(blen - UNDERRUN, 3), deck=False, kingpin_setback=setback,
                              rear_overhang=min(3.85 if axles >= 3 else 3.05, length * 0.33))
    fr = b.add(ch, name="chassis")
    body = body_box(length=blen, height=height, reefer=reefer)
    bi = b.attach(body, to=fr, socket="body", child_socket="front", name="body")
    _running_gear(b, fr, axles=axles, singles=singles, coupled=coupled)
    m = b.buf()
    xb = sock(ch, "bogie").x
    _side_guards(m, sock(ch, "landing").x - 0.6, xb + TS * (axles - 1) / 2 + TYRE_R + 0.25, sock(ch, "body").z + 0.14)
    b.commit("side_guards", m)
    _trailer_sockets(b, ch)
    b.socket("top", at=bi.matrix_basis @ sock(body, "top"))
    b.socket("rear_sill", at=bi.matrix_basis @ sock(body, "rear_sill"))


@assembly("Trailer.Tank", show=[dict(coupled=False)])
def trailer_tank(b, length=11.0, axles=3, d=2.5, section="ellipse", coupled=True, singles=True):
    """Road tanker semi-trailer (fuel / chemicals / water): P.Body.Tank barrel on a bare
    P.Chassis.Trailer.Flat(deck=False) frame, tridem / tandem with mudguards, landing gear.
    ORIGIN: trailer origin = kingpin, z=0 at the coupler plate underside (STD FIFTH_WHEEL_Z above ground).
    Extent: x +1.1 .. 1.1-length (underrun bar 0.15 further), y +-1.27, z -1.25 (ground) .. about +2.2
    (shell top; handrail +2.67 = 3.9 above ground) for the default ellipse.  The tridem centre is 3.1 m
    (tandem 2.4 m) ahead of the barrel's rear end.
    Params: length (barrel); axles 2 | 3; d (barrel width); section 'ellipse' | 'round'; coupled; singles.
    Sockets: kingpin, ground, bogie, rear, hitch, top (shell top centre), outlet (rear cabinet, right)."""
    ch = chassis_trailer_flat(length=length, deck=False, kingpin_setback=1.1,
                              rear_overhang=min(3.1 if axles >= 3 else 2.4, length * 0.33))
    fr = b.add(ch, name="chassis")
    body = body_tank(length=length, d=d, section=section, compartments=max(1, int(round(length / 2.75))))
    bi = b.attach(body, to=fr, socket="body", child_socket="front", name="body")
    _running_gear(b, fr, axles=axles, singles=singles, coupled=coupled)
    _trailer_sockets(b, ch)
    b.socket("top", at=bi.matrix_basis @ sock(body, "top"))
    b.socket("outlet", at=bi.matrix_basis @ sock(body, "outlet"))


@assembly("Trailer.Tipper", show=[dict(coupled=False), dict(tilt=40, load=0.0)])
def trailer_tipper(b, length=9.2, axles=3, tilt=0.0, load=0.0, coupled=True, singles=False, height=1.7):
    """End-dump (tipper) semi-trailer for aggregates / ore / grain: P.Body.Dump tray with front telescopic hoist
    on a bare P.Chassis.Trailer.Flat(deck=False) frame, tridem / tandem with mudguards, landing gear; optional
    P.Load.Heap in the tray.
    ORIGIN: trailer origin = kingpin, z=0 at the coupler plate underside (STD FIFTH_WHEEL_Z above ground).
    Extent (tilt 0): x +1.1 .. 1.1-length (underrun bar 0.15 further), y +-1.27, z -1.25 (ground) .. 0.16 + height + 0.05 (about 3.2 m
    above ground).
    Params: length (tray / frame); axles 2 | 3; tilt (tray angle, 0..50 deg); load (0..1 fill of the tray,
    drawn only while tilt < 8); coupled; singles; height (tray side height above the frame).
    Sockets: kingpin, ground, bogie, rear, hitch, load (tray floor centre; follows the tilt), hinge."""
    ch = chassis_trailer_flat(length=length, deck=False, kingpin_setback=1.1,
                              rear_overhang=min(3.1 if axles >= 3 else 2.4, length * 0.36))
    fr = b.add(ch, name="chassis")
    body = body_dump(length=length, width=2.5, height=height, tilt=tilt, canopy=0.0, headboard=0.05)
    bi = b.attach(body, to=fr, socket="body", child_socket="front", name="body")
    _running_gear(b, fr, axles=axles, singles=singles, coupled=coupled)
    if load > 0 and tilt < 8:
        tray_load(b, body, bi, load, length - 0.9, 2.5 - 0.3, height)
    _trailer_sockets(b, ch)
    b.socket("load", at=(bi.matrix_basis @ sockets(body)["load"]).translation)
    b.socket("hinge", at=bi.matrix_basis @ sock(body, "hinge"))


def tray_load(b, body, bi, load, tray_l, tray_w, height, name="load"):
    """Put a P.Load.Heap inside a P.Body.Dump instance `bi` (of collection `body`) in builder b: skirted heap
    whose rim sits `load` (0..1) of the way up the tray wall, placed in the (tilting) frame of the body's
    'load' socket.  tray_l / tray_w = inside size of the tray, height = the body's height.  Returns the
    instance object."""
    load = max(0.05, min(1.0, load))
    depth = height - 0.27                       # tray floor -> side top
    rim = depth * (0.35 + 0.55 * load)          # heap skirt top above the floor
    hp = load_heap(length=round(tray_l - 0.25, 2), width=round(tray_w, 2), height=round(0.25 + 0.45 * load, 2),
                   skirt=round(rim, 2))
    M = bi.matrix_basis @ sockets(body)["load"]
    ob = b.add(hp, name=name)
    ob.matrix_basis = M @ xform((0.2, 0, rim))
    return ob


# ------------------------------------------------------------------------------------------------
# converter dolly (road trains)
# ------------------------------------------------------------------------------------------------
@assembly("Dolly.Converter", show=[{}])
def dolly_converter(b, axles=2, drawbar=2.3):
    """Converter dolly for road trains / A-doubles: P.Chassis.Dolly + P.FifthWheel on P.Axle.Trailer axles
    with P.Mudguard.Truck.  Hook its 'eye' to the 'hitch' of the unit in front and drop the next
    semi-trailer's kingpin on 'fifth_wheel'.
    ORIGIN: on the GROUND, centreline, x=0 under the fifth wheel (= axle group centre).
    Extent: x -(half bogie + 0.75) .. +(half bogie + 0.55 + drawbar) (tandem: -1.43 .. +3.53), y +-1.27,
    z 0 .. 1.25.
    Params: axles 1..3; drawbar (length ahead of the frame).
    Sockets: fifth_wheel (kingpin point, STD FIFTH_WHEEL_Z), eye (towing eye, 0.85 above ground), rear."""
    axles = max(1, min(3, int(axles)))
    ch = chassis_dolly(axles=axles, drawbar=drawbar)
    fr = b.add(ch, at=(0, 0, FTOP), name="frame")
    b.attach(fifth_wheel(), to=fr, socket="fifth_wheel", name="fifth_wheel")
    for i, dx in enumerate(_bogie_offsets(axles)):
        b.attach(trailer_axle(), to=fr, socket="bogie", at=(dx, 0, 0), name=f"axle_{i + 1}")
    b.attach(mudguard_truck(tandem=axles > 1, spacing=TS * max(1, axles - 1)), to=fr, socket="bogie", name="guards")
    b.socket("fifth_wheel", at=(0, 0, FTOP + sock(fifth_wheel(), "kingpin").z))
    e = sock(ch, "eye")
    b.socket("eye", at=(e.x, 0, FTOP + e.z))
    b.socket("rear", at=(sock(ch, "rear").x, 0, FTOP))
