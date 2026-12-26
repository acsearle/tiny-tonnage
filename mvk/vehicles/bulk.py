"""Giant bulk-handling machines for the open-cut mine / stockyard / export port scenario, and the
assemblies they share.

The point of this module is REUSE: one slewing superstructure (A.Superstructure.Boom = P.Deck.Slew +
luffing A.Boom.BucketWheel or A.Boom.Conveyor + P.Tower.Pylon + A.Boom.Counterweight + P.Stay.Rope stays
+ P.Cab.Operator) is put

  * on a three-point crawler substructure (P.Substructure.Tripod on 3 x A.Crawler.Twin)
        -> V.BucketWheelExcavator, V.Spreader
  * on a rail portal (A.Portal.Slew = 2 x P.Leg.Portal + 4 x A.Bogie.CraneRail + P.Girder.Ring), fed by
    an A.Tripper                 -> V.StackerReclaimer, V.Stacker, V.ShipLoader

Conventions: +X front / boom direction at slew=0 / rail direction, +Y left, +Z up.
ORIGIN EXCEPTION: every machine here has its origin on its main SLEW AXIS (rail top for the rail
machines, ground for the crawler machines), NOT at the centre of its bounding box as the README asks of
vehicles: the booms slew and luff and a trailing tripper / receiving bridge is 55-80 m long, so the box
centre moves with the pose while the slew axis is what a layout has to place on the track / bench.

Slewing clearances (checked with a triangle-level overlap sweep): the superstructure of the fed machines
keeps its whole rear sector free between deck level and the counterweight boom, so with a tripper the
rail machines slew +-110 deg from the travel direction, and the spreader's superstructure +-100 deg
relative to its receiving bridge.  Overlaps that remain are joints by design: hinge pins in their lugs,
head pulleys inside the closed hoods of P.Chute.Transfer / P.Spout.Loader, rope ends on their lugs."""
from math import sin, cos, tan, radians, degrees, atan, asin
from mathutils import Vector
from mvk.core import assembly, vehicle, sock, sockets, xform, local_matrix, coll_bounds
from mvk.parts.structures import (boom_lattice, leg_portal, house_machinery, counterweight, slew_ring,
                                  winch_drum, girder_box, stairs, ladder)
from mvk.parts.bulk import conveyor, conveyor_geom, chute_transfer, hopper_feed
from mvk.parts.crawler import track_crawler, crawler_layout
from mvk.parts.rail import wheel_cranerail
from mvk.parts.cabs import cab_operator
from mvk.parts.giants import (stay_between, stay_aimed, tower_pylon, deck_slew, girder_ring, substructure_tripod,
                              spout_loader, livery_house, livery_hazard)
from mvk.assemblies.booms import boom_conveyor, boom_bucket_wheel
from mvk.assemblies.running_gear import bogie_cranerail


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ==============================================================================================
# assemblies
# ==============================================================================================
@assembly("Crawler.Twin", show=[{}, dict(length=9.0, height=2.2, width=1.8, gauge=4.4)])
def crawler_twin(b, length=12.0, height=3.0, width=2.6, gauge=6.0):
    """Twin crawler group of a giant machine (BWE, spreader, mobile transfer conveyor): two P.Track.Crawler
    units side by side on a transverse yoke, with a ball pedestal on top on which one support point of
    the machine's substructure rests (the group can swivel for steering: rotate the instance about Z).
    ORIGIN: ground, centre of the group; tracks run along X.
    Extent: x +-length/2, y +-(gauge/2 + width/2), z 0 .. height + 1.0.
    Params: length, height, width (of each crawler unit, see P.Track.Crawler), gauge (centre distance of
      the two tracks).
    Sockets: pivot (0, 0, height + 1.0: ball centre = support point), track_l, track_r."""
    tc = track_crawler(length=length, height=height, width=width)
    lay = crawler_layout(length, height, width)
    for s, n in ((1, "track_l"), (-1, "track_r")):
        b.add(tc, at=(0, s * gauge / 2, 0), name=n)
        b.socket(n, at=(0, s * gauge / 2, 0))
    z0, z1 = lay["frame_z0"] + 0.1 * height, lay["frame_z1"] - 0.04 * height
    zp = height + 1.0
    m = b.buf()
    bl = 0.24 * length
    m.box((bl, gauge, z1 - z0), at=(0, 0, z0), origin='b')
    for s in (-1, 1):                                     # stiffening collars where the yoke enters the frames
        m.box((bl + 0.3, 0.25, z1 - z0 + 0.3), at=(0, s * (gauge / 2 - width / 2 - 0.1), z0 - 0.15), origin='b')
    gi = gauge - width - 0.5                              # clear width between the tracks
    m.extrude([(-gi / 2, z1 - 0.05), (gi / 2, z1 - 0.05), (1.3, zp - 0.45), (-1.3, zp - 0.45)], bl * 0.8, plane='YZ')
    m.cyl(1.1, 0.5, axis='Z', at=(0, 0, zp - 0.3), mat="metal", segs=12)
    m.lathe([(0.0, 0.25), (0.6, 0.1), (0.85, -0.3), (0.85, -0.45)], axis='Z', at=(0, 0, zp), mat="metal", segs=12)
    b.commit("yoke", m)
    b.socket("pivot", at=(0, 0, zp))


@assembly("Boom.Counterweight", show=[{}, dict(length=20, width=4.2, depth=2.8), dict(length=11, width=4.2, depth=2.0,
                                                                                    house=False)])
def boom_counterweight(b, length=26.0, width=5.0, depth=3.2, house=True):
    """Counterweight boom of a BWE / stacker-reclaimer / ship loader: a level lattice boom (P.Boom.Lattice)
    hinged to the pylon, decked on top, carrying the machinery house (P.House.Machinery) with the boom
    hoist winch (P.Winch.Drum) behind it and the ballast box (P.Counterweight slabs) on the end.  With
    house=False it is the compact ballast arm of a plain stacker: open deck, winch, ballast.
    The back-stays land on lugs on the two TOP CHORDS (y = +-width/2), outside the house.
    ORIGIN: foot hinge pin centre (pin axis Y); extends +X (mount it rotated 180 deg so it points to the
      rear of the machine).
    Extent: x 0 .. length + 0.19 length (ballast), y +-(width/2 + 0.45), z -depth/2 .. depth/2 + ~5.5
      (house) or + 2.2 (no house).
    Params: length (pin to the tip frame), width, depth (truss section at the foot), house.
    Sockets: foot, tip (centre of the tip frame), deck (deck top above the foot bay), stay_tip / stay_mid
      (deck level on the centreline at the tip / at 55 %) and stay_tip_l / _r, stay_mid_l / _r (the rope
      lugs on the chords at those stations), under (bottom chord level at 45 % length: hang things below
      the boom here), winch (rope leaving the hoist drum; only if the winch fits), ballast (top of the
      ballast)."""
    L, W, D = float(length), float(width), float(depth)
    lat_c = boom_lattice(length=L, w0=W, h0=D, w1=W, h1=round(0.75 * D, 3), align='top', tip='frame')
    b.add(lat_c, name="lattice")
    zt = sock(lat_c, "top_foot").z
    x0 = sock(lat_c, "top_foot").x
    zd = zt + 0.22
    m = b.buf()
    m.box((L - x0, W + 0.5, 0.1), at=((L + x0) / 2, 0, zd - 0.05), mat="metal")
    for s in (-1, 1):
        m.handrail([(x0, s * (W / 2 + 0.2), zd), (L, s * (W / 2 + 0.2), zd)], post_every=2.6)
    m.handrail([(x0, -W / 2 - 0.2, zd), (x0, -0.6, zd)], post_every=2.6)
    m.handrail([(x0, 0.6, zd), (x0, W / 2 + 0.2, zd)], post_every=2.6)
    wn_c = winch_drum(d=1.6, width=round(min(2.6, W - 2.2), 2))
    if house:
        hl = round(_clamp(0.42 * L, 6.0, 14.0), 2)
        hs_c = house_machinery(length=hl, width=round(W - 1.3, 2), height=round(_clamp(0.9 * W, 3.4, 5.0), 2),
                               platform=False)
        b.add(hs_c, at=(x0 + 0.8 + hl / 2, 0, zd), name="house")
        livery_house(m, (x0 + 0.8 + hl / 2, 0, zd), hl, W - 1.3, _clamp(0.9 * W, 3.4, 5.0))
        xw = x0 + 0.8 + hl + 2.2
    else:
        xw = x0 + 0.42 * (L - x0)
    if xw + 2.6 < L:
        b.add(wn_c, at=(xw, 0, zd), rot=(0, 0, 180), name="winch")
        b.socket("winch", at=(xw, 0, zd + sock(wn_c, "rope").z))
    # ballast box beyond the tip, bottom level with the tip's bottom chords
    bl, bh = round(0.19 * L, 2), round(1.15 * D, 2)
    zb = sock(lat_c, "bottom_tip").z - 0.15
    cw_c = counterweight(length=bl, width=round(W + 0.8, 2), height=bh)
    b.add(cw_c, at=(L + bl / 2 + 0.05, 0, zb), name="ballast")
    for s in (-1, 1):                                     # cradle beams under the ballast
        m.beam((L - 0.4, s * W * 0.3, zb - 0.2), (L + bl + 0.1, s * W * 0.3, zb - 0.2), 0.4, 0.4)
    xm, xt = sock(lat_c, "top_mid").x, sock(lat_c, "top_tip").x - 0.4
    for x, n in ((xm, "stay_mid"), (xt, "stay_tip")):     # rope lugs on the chords
        b.socket(n, at=(x, 0, zd + 0.25))
        for s, k in ((1, "_l"), (-1, "_r")):
            m.extrude([(x - 0.45, zd), (x + 0.45, zd), (x + 0.12, zd + 0.4), (x - 0.12, zd + 0.4)], 0.12, plane='XZ',
                      at=(0, s * W / 2, 0), mat="metal")
            b.socket(n + k, at=(x, s * W / 2, zd + 0.25))
    b.commit("deck", m)
    b.socket("foot", at=(0, 0, 0))
    b.socket("tip", at=sock(lat_c, "tip"))
    b.socket("deck", at=(x0, 0, zd))
    b.socket("under", at=(0.45 * L, 0, -D / 2 - 0.1))
    b.socket("ballast", at=(L + bl / 2, 0, zb + bh))


def _boom_depth(boom_c, boom, L, d):
    """Truss depth h0 at the foot of a boom assembly.  A.Boom.Conveyor: from its 'bottom_tip' socket (the
    bottom chords are level at -h0/2).  A.Boom.BucketWheel exports no socket on its bottom chord, so its
    rule is repeated here (see UPSTREAM in the hand-over notes)."""
    if boom == 'wheel':
        return max(2.6, 0.1 * L, 0.3 * d)
    return -2.0 * sock(boom_c, "bottom_tip").z


@assembly("Superstructure.Boom", show=[{}, dict(boom='conveyor', boom_length=38, belt_w=1.4, luff=8, cw_length=11.4,
                                                tower_h=15.2, tower_x=4.5, struts=False, deck_front=6.8,
                                                deck_rear=4.5, deck_w=9.0, cab='deck', house=False,
                                                hopper=False, luff_down=8.0)])
def superstructure_boom(b, boom='wheel', boom_length=40.0, wheel_d=12.0, belt_w=1.8, luff=-4.0, cw_length=None,
                        cw_z=None, tower_h=None, tower_x=2.5, struts=True, deck_front=5.0, deck_rear=8.5,
                        deck_w=10.0, cab='boom', hopper=True, load=False, house=True, feed_h=3.8, luff_down=12.0,
                        luff_up=14.0, pivot_clear=0.7, cw_clear=2.5, tip=True):
    """The slewing superstructure shared by ALL the giant boom machines: slewing deck (P.Deck.Slew) with
    the luffing main boom on its hinge pedestals - a bucket-wheel boom (A.Boom.BucketWheel) or a plain
    conveyor boom (A.Boom.Conveyor) - a twin-leg lattice pylon (P.Tower.Pylon) straddling the boom, a
    level counterweight boom (A.Boom.Counterweight) hinged to the back of the pylon, rope stays
    (P.Stay.Rope, one per boom chord) from the pylon head sheaves to both booms, a caged P.Ladder up the
    front of one pylon leg to a catwalk leading to the counterweight boom deck, and an operator cab
    (P.Cab.Operator 'crane', scaled 1.4).
    Put it on a slew ring on a crawler substructure (bucket-wheel excavator, spreader) or on a rail portal
    (stacker-reclaimer, stacker, ship loader) and rotate the instance about Z to slew.
    The boom's inner belt end lies exactly on the slew axis, above the deck's central hopper.
    Two layouts:  struts=True, tower_x ~2.5 - the pylon stands just ahead of the slew axis and is propped
    by raking back-struts on the rear deck corners (bucket-wheel excavator: nothing is fed in from
    behind);  struts=False, tower_x ~4.5 - the pylon is a plane frame at the deck FRONT, so that the whole
    rear sector is clear between the deck handrail and the counterweight boom for a feeding conveyor (the
    head of a tripper or of a receiving bridge on the slew axis, socket 'feed'); such a feeder may come in
    from anywhere within about +-110 degrees of straight behind.
    ORIGIN: slew axis at the underside of the deck (= P.SlewRing 'top').  Boom towards +X.
    Extent (defaults): x -31 .. +45, y about +-6, z 0 .. tower_h + 3.
    Params: boom 'wheel' | 'conveyor'; boom_length, wheel_d, belt_w (see the boom assemblies); luff
      (degrees, + = up; -luff_down .. +16); cw_length (counterweight boom; None = 0.55 boom_length);
      cw_z (its hinge height above the origin; None = just high enough for a feeder head to pass under
      it: feed + cw_clear + half its depth); tower_h (pylon height above the deck; None = 0.6 boom_length);
      tower_x, struts (see above); deck_front / deck_rear / deck_w (slewing deck); cab 'boom' (hung
      beside the boom: behind the wheel / near the tip) | 'deck' (on a bracket outboard of the deck front
      corner) | 'none'; hopper (central hopper on the deck); load (burden on a conveyor boom's belt);
      house (machinery house on the counterweight boom); feed_h (height of the 'feed' socket above the
      boom pin); luff_down (largest downward luff the deck front must clear; sets the boom pin height
      together with pivot_clear, the clearance of the boom's bottom chord over the deck front edge),
      cw_clear (see cw_z), luff_up (largest upward luff), tip (False: leave the rig point to the caller).
    Rig: joint boom (pitch, -luff_down .. luff_up); the stays stretch along and the cab under the boom stays level, the
      counterweight boom does not move.  Points tip (wheel centre / belt discharge), dust (cutting edge).
      boom='wheel': joint wheel.
    Sockets: slew (origin), deck_top, deck_rear, deck_front, boom_pivot, boom_tip (wheel centre / belt
      discharge point, posed), boom_stay, boom_feed (the boom belt on the slew axis at luff 0), apex
      (pylon sheave pin), cw_foot, cw_tip, cw_under (bottom-chord level under the counterweight boom at
      45 % of its length), cw_stay_mid_l / _r, cw_stay_tip_l / _r (back-stay lugs on its chords), hang (underside of the counterweight boom ON the slew axis: swivel point for
      hanging a feeder head; only meaningful with tower_x >= 4), feed (on the slew axis feed_h above the
      boom pin: belt level at the head of a feeding tripper / bridge), hopper (deck hopper rim), cab (cab
      floor centre);  boom='wheel' also wheel_bottom, wheel_front."""
    if boom not in ('wheel', 'conveyor'):
        raise ValueError("A.Superstructure.Boom: boom must be 'wheel' or 'conveyor'")
    L, bw = float(boom_length), float(belt_w)
    w = round(bw + 1.3, 3)                                # boom truss width (mvk.assemblies.booms)
    if boom == 'wheel':
        boom_c = boom_bucket_wheel(length=L, wheel_d=wheel_d, belt_w=bw)
        inner = sock(boom_c, "discharge")
    else:
        boom_c = boom_conveyor(length=L, belt_w=bw, load=load)
        inner = sock(boom_c, "tail")
    h0 = _boom_depth(boom_c, boom, L, wheel_d)
    depth = 1.4
    pivot_x = -round(inner.x, 3)
    pivot_z = round(depth + h0 / 2 + (deck_front - pivot_x) * tan(radians(luff_down)) + pivot_clear, 2)
    feed_z = pivot_z + feed_h
    cw_len = round(0.55 * L, 1) if cw_length is None else float(cw_length)
    cw_d = round(_clamp(0.125 * cw_len, 2.6 if house else 2.0, 3.6), 2)
    cw_zz = round(feed_z + cw_clear + cw_d / 2, 2) if cw_z is None else float(cw_z)
    H = round(0.6 * L, 1) if tower_h is None else float(tower_h)
    H = max(H, cw_zz - depth + cw_d / 2 + 2.5)
    cw_w = round(_clamp(0.5 * deck_w, 3.6, 5.5), 2)
    leg = round(_clamp(0.058 * H, 1.2, 1.9), 2)
    tw = round(cw_w - 0.6, 2)                             # head sheaves nearly above the counterweight boom chords
    # pylon foot width: the boom with its side walkway has to pass between the legs at pin level
    t = _clamp((pivot_z - depth + 1.5) / H, 0.0, 0.6)
    need = w / 2 + 1.55 + 0.5 * leg * (1 - 0.4 * t)
    pw = round(max(deck_w - 1.6 * leg, 2 * (need - tw / 2 * t) / (1 - t)), 2)
    deck_c = deck_slew(front=deck_front, rear=deck_rear, width=deck_w, depth=depth, pivot_x=pivot_x, pivot_z=pivot_z,
                       hinge_w=round(w + 0.7, 3), hopper=hopper, chamfer_front=1.0, rail_gap=round(w + 3.4, 2),
                       pad_x=tower_x, pad_y=round(pw / 2, 2), pad=round(1.5 * leg + 0.2, 2))
    b.add(deck_c, name="deck")
    piv = sock(deck_c, "boom_pivot")
    bp = b.joint("boom", "pitch", at=piv, rot=(0, -luff, 0), min=-luff_down, max=luff_up, rate=0.4)
    b.add(boom_c, parent=bp, name="boom")
    if tip:
        b.rig(b.empty("tip", at=sock(boom_c, "tip"), parent=bp), name="tip")
    if boom == 'wheel':                                   # cutting edge, low at the front of the wheel
        c = 0.5 * wheel_d * cos(radians(45))
        b.rig(b.empty("dust", at=sock(boom_c, "tip") + Vector((c, 0, -c)), parent=bp), name="dust")
    Mb = xform(piv, (0, -luff, 0))

    def posed(name, off=(0, 0, 0)):
        return Mb @ (sock(boom_c, name) + Vector(off))
    crl = sock(deck_c, "corner_rl")
    tw_c = tower_pylon(height=H, width=pw, top_width=tw, leg=leg,
                       portal_h=round(cw_zz - depth + 0.9 * cw_d + 1.0, 2), mount_z=round(cw_zz - depth, 2),
                       mount_w=cw_w, strut=round(tower_x - crl.x - 0.7, 2) if struts else 0.0,
                       strut_y=round(crl.y - 0.75, 2))
    tw_i = b.add(tw_c, at=(tower_x, 0, depth), name="pylon")
    T = Vector((tower_x, 0, depth))
    cw_c = boom_counterweight(length=cw_len, width=cw_w, depth=cw_d, house=house)
    cw = b.attach(cw_c, to=tw_i, socket="mount", rot=(0, 0, 180), name="cw_boom")
    Mc = local_matrix(cw)
    # stays: one rope per chord, from the two head sheave blocks
    names = ("stay", "stay_tip", "stay_head") if boom == 'wheel' else ("stay", "stay_tip")
    for k, s in (("l", 1), ("r", -1)):
        af, ar = T + sock(tw_c, "stay_front_" + k), T + sock(tw_c, "stay_rear_" + k)
        for i, n in enumerate(names):                     # one sheave of the 3-sheave block each
            dy = Vector((0, 0.2 * (i - (len(names) - 1) / 2), 0))
            off, lug = Vector((0, s * w / 2, 0.2)), "lug_%s_%s" % (n, k)
            b.rig(b.empty(lug, at=sock(boom_c, n) + off, parent=bp), name=lug)
            stay_aimed(b, "%s_%s" % (n, k), af + dy, posed(n, off), lug, r=0.09)
        # the hinge is turned 180 deg, so the counterweight boom's own left is the machine's right
        for i, n in enumerate(("stay_mid", "stay_tip")):
            dy = Vector((0, 0.2 * (i - 0.5), 0))
            stay_between(b, ar + dy, Mc @ sock(cw_c, n + ("_r" if k == "l" else "_l")), r=0.09,
                         name="backstay_%s_%s" % (n, k))
    m = b.buf()
    # caged ladder up the FRONT face of one pylon leg (the side without the boom walkway), following the
    # leg's rake, to a catwalk round the outside of the leg and back to the counterweight boom deck
    sl = 1 if boom == 'wheel' else -1
    cd = Mc @ sock(cw_c, "deck")
    hz = cd.z - depth
    rake = (pw / 2 - tw / 2) / H
    xl = tower_x + 0.75 * leg + 0.03
    yt = pw / 2 - hz * rake                               # |y| of the leg centre at catwalk level
    b.add(ladder(height=round(hz * (1 + rake * rake) ** 0.5, 2)), at=(xl, sl * pw / 2, depth),
          rot=(sl * degrees(atan(rake)), 0, 0), name="ladder")
    yo = yt + 0.5 * leg * (1 - 0.4 * hz / H) + 0.15
    zc = cd.z - 0.03
    xr = cd.x - 1.0
    for x0_, x1_, y0_, y1_ in ((xl - 0.2, xl + 1.1, yt + 0.42, yo + 1.0), (xr, xl + 1.1, yo, yo + 1.0),
                               (xr, cd.x, cw_w / 2 + 0.25, yo)):
        m.box((x1_ - x0_, y1_ - y0_, 0.06), at=((x0_ + x1_) / 2, sl * (y0_ + y1_) / 2, zc), mat="metal")
    m.handrail([(xl + 1.1, sl * (yt + 0.42), cd.z), (xl + 1.1, sl * (yo + 1.0), cd.z), (xr, sl * (yo + 1.0), cd.z),
                (xr, sl * (cw_w / 2 + 0.3), cd.z)], post_every=2.5)
    for x in (tower_x, xr + 0.5):                         # brackets under the catwalk
        m.beam((x, sl * (yo - 0.15 if x == tower_x else cw_w / 2), cd.z - 1.3), (x, sl * (yo + 0.9), cd.z - 0.1), 0.14, 0.14,
               up=(1, 0, 0))
    # cab
    cs = 1.4                                              # these cabs are bigger than a crane's
    cab_c = cab_operator(style='crane')
    ch = sock(cab_c, "roof").z * cs
    if cab == 'boom':
        side = 1 if boom == 'wheel' else -1
        xc = (sock(boom_c, "tip").x - wheel_d / 2 - 2.8) if boom == 'wheel' else 0.8 * L
        yc = side * (w / 2 + 2.3)
        zb = -h0 / 2
        g = b.buf()
        for dx in (-0.9, 0.9):
            g.beam((xc + dx, side * (w / 2 - 0.1), zb), (xc + dx, yc + side * 0.6, zb), 0.25, 0.3)
            g.beam((xc + dx, side * w / 2, zb + 0.5 * h0), (xc + dx, yc, zb + 0.1), 0.16, 0.16)
        g.beam((xc - 1.0, yc, zb), (xc + 1.0, yc, zb), 0.25, 0.3)
        g.tube((xc, yc - 0.55, zb - 0.3), (xc, yc + 0.55, zb - 0.3), 0.09, segs=6)
        for dy in (-0.45, 0.45):
            g.box((0.3, 0.08, 0.5), at=(xc, yc + dy, zb - 0.2))
        b.commit("cab_bracket", g, parent=bp)
        pin = Mb @ Vector((xc, yc, zb - 0.3))
        cab_at = Vector((0.2, 0, -0.45 - ch))             # in cab_level space
        # the cab swings from its pin and stays level: it aims at a point 10 km ahead at the same height
        b.rig(b.empty("horizon", at=pin + Vector((1e4, 0, 0))), name="horizon")
        lv = b.rig(b.empty("cab_level", at=(xc, yc, zb - 0.3), rot=(0, luff, 0), parent=bp), name="cab_level", aim="horizon")
        g = b.buf()
        for dy in (-0.45, 0.45):
            g.beam((0, dy, 0), (-0.5, dy, -0.5), 0.1, 0.1)
            g.beam((0, dy, 0), (0.6, dy, -0.5), 0.1, 0.1)
        g.box((2.2, 1.3, 0.1), at=(0.1, 0, -0.45))
        b.commit("cab_hanger", g, parent=lv)
    elif cab == 'deck':
        # outboard of the deck front corner, on the boom-walkway side (opposite the ladder), clear of the
        # pylon foot: a column on the deck edge with a cantilever bracket and knee
        sc = -sl
        hw = deck_w / 2
        cab_at = Vector((deck_front - 0.4, sc * (hw + 1.5), depth + 2.4))
        yc0, yc1 = sc * (hw - 0.45), sc * (hw + 2.6)
        zf = cab_at.z - 0.12
        m.box((0.45, 0.45, zf - depth), at=(cab_at.x, yc0, depth), origin='b')
        for dx in (-1.0, 1.0):
            m.beam((cab_at.x + dx, yc0, zf - 0.15), (cab_at.x + dx, yc1, zf - 0.15), 0.25, 0.3)
        m.beam((cab_at.x - 1.1, yc0, zf - 0.15), (cab_at.x + 1.1, yc0, zf - 0.15), 0.25, 0.3)
        m.beam((cab_at.x, yc0, depth + 0.3), (cab_at.x, sc * (hw + 2.0), zf - 0.3), 0.22, 0.22, up=(1, 0, 0))
        m.box((3.0, abs(yc1 - yc0) + 0.2, 0.08), at=(cab_at.x, (yc0 + yc1) / 2, zf), origin='b', mat="metal")
        m.handrail([(cab_at.x - 1.5, yc0, cab_at.z), (cab_at.x - 1.5, yc1, cab_at.z)], post_every=1.6)
    if cab in ('boom', 'deck'):
        b.add(cab_c, at=cab_at, scale=cs, name="cab", parent=lv if cab == 'boom' else None)
        b.socket("cab", at=cab_at + (pin if cab == 'boom' else Vector()))
    b.commit("fittings", m)
    for s, n in ((1, "l"), (-1, "r")):                    # pylon floods onto the deck and the ground beside it
        y = s * (0.225 * pw + 0.275 * tw + 0.39 * leg)         # outer face of the leg at that height
        b.box("lamp_" + n, (0.6, 0.35, 0.3), at=(tower_x, y + s * 0.15, depth + 0.55 * H + 0.1), rot=(s * 30, 0, 0), mat="lens")
        b.light("pylon_" + n, "mast", at=(tower_x, y + s * 0.4, depth + 0.55 * H), pitch=-62, yaw=s * 70,
                cd=26000, range=40, color=(0.90, 0.95, 1.00))
    b.socket("slew", at=(0, 0, 0))
    b.socket("deck_top", at=sock(deck_c, "top"))
    b.socket("deck_rear", at=sock(deck_c, "rear"))
    b.socket("deck_front", at=sock(deck_c, "front"))
    b.socket("boom_pivot", at=piv)
    b.socket("boom_tip", at=posed("tip"))
    b.socket("boom_stay", at=posed("stay"))
    b.socket("boom_feed", at=(0, 0, pivot_z + inner.z))
    b.socket("apex", at=T + sock(tw_c, "apex"))
    b.socket("cw_foot", at=Mc @ sock(cw_c, "foot"))
    b.socket("cw_tip", at=Mc @ sock(cw_c, "tip"))
    b.socket("cw_under", at=Mc @ sock(cw_c, "under"))
    b.socket("hang", at=(0, 0, cw_zz - cw_d / 2 - 0.25))
    b.socket("feed", at=(0, 0, feed_z))
    for k in ("stay_mid_l", "stay_mid_r", "stay_tip_l", "stay_tip_r"):
        b.socket("cw_" + k, at=Mc @ sock(cw_c, k))
    if hopper:
        b.socket("hopper", at=sock(deck_c, "hopper"))
    if boom == 'wheel':
        b.socket("wheel_bottom", at=posed("wheel_bottom"))
        b.socket("wheel_front", at=posed("wheel_front"))


@assembly("Portal.Slew", show=[{}, dict(gauge=12.0, base=12.0, height=10.0, slew_d=7.0, bogie_wheels=8)])
def portal_slew(b, gauge=9.0, base=9.0, height=7.0, slew_d=7.0, bogie_wheels=4, w=1.2):
    """Travelling rail portal with a slew ring on top: the undercarriage of stacker-reclaimers, stackers
    and ship loaders.  Two P.Leg.Portal frames (one over each rail, sill along the rail) on four
    A.Bogie.CraneRail balancer bogies, tied by P.Girder.Box cross girders, a platform deck with handrail,
    a P.Girder.Ring and a P.SlewRing on top, a central chute down to the yard conveyor that passes
    through the portal, and a stair from the ground.
    ORIGIN: rail top, centre of the portal (= slew axis).  Rails along X at y = +-gauge/2.
    Extent: x +-(base/2 + 1.1 w + bogie overhang), y +-(gauge/2 + 1.0) (+ stair on +Y), z 0 .. height + 2.1.
    Params: gauge (crane rail gauge), base (bogie pin distance along the rail), height (rail to the top of
      the leg frames = platform level), slew_d (slew ring diameter), bogie_wheels 2 | 4 | 8 (per corner),
      w (leg section).
    Sockets: slew (top of the slew ring: A.Superstructure.Boom origin), deck (platform centre), chute
      (bottom of the central chute, over the yard belt), rail_l, rail_r, sill_end (pin hole of the
      coupling lugs on the rear (-X) sill ends, given at y=0: a trailing tripper's drawbars couple at
      y = +-gauge/2 there)."""
    leg_c = leg_portal(height=height, spread=base, w=w, bogie_wheels=bogie_wheels)
    for s in (1, -1):
        leg = b.add(leg_c, at=(0, s * gauge / 2, 0), name="frame_l" if s > 0 else "frame_r")
        bg_c = bogie_cranerail(wheels=bogie_wheels, mirror=(s < 0))
        for k in ("bogie_a", "bogie_b"):
            b.attach(bg_c, to=leg, socket=k, child_socket="pivot")
        b.socket("rail_l" if s > 0 else "rail_r", at=(0, s * gauge / 2, 0))
    gh = round(max(1.0, w), 2)
    gl = round(gauge - 0.9 * w, 2)
    gd_c = girder_box(length=gl, w=round(0.8 * w, 2), h=gh, walkway=False)
    ztop = sock(leg_c, "cap").z
    for sx in (-1, 1):
        for x in (sock(leg_c, "top_b").x * sx, sock(leg_c, "top_b").x * sx * 0.38):
            b.add(gd_c, at=(x, -gl / 2, ztop - gh / 2 - 0.08), rot=(0, 0, 90))
    m = b.buf()
    dl, dw = base + 1.6 * w + 0.5, gauge + w + 0.5
    zd = ztop + 0.12
    zs = sock(leg_c, "sill_mid").z
    zl = zs + 0.42 * (ztop - w - zs)
    for sx in (-1, 1):                                    # paintwork: leg bands, sill ends, deck edge
        for sy in (-1, 1):
            m.box((w + 0.08, 0.9 * w + 0.08, min(1.6, 0.3 * (ztop - zs))), at=(sx * base / 2, sy * gauge / 2, zl), mat="trim")
            livery_hazard(m, (sx * (base / 2 + 1.1 * w + 0.04), sy * gauge / 2, zs - 0.55 * w), w, 0.7 * w,
                          yaw=0 if sx > 0 else 180)
        m.box((0.05, dw + 0.1, 0.35), at=(sx * (dl / 2 + 0.03), 0, zd - 0.17), mat="trim")
        m.box((dl, 0.05, 0.35), at=(0, sx * (dw / 2 + 0.03), zd - 0.17), mat="trim")
    m.box((dl, dw, 0.12), at=(0, 0, ztop), origin='b', mat="metal")
    m.handrail([(-dl / 2, -dw / 2, zd), (dl / 2, -dw / 2, zd), (dl / 2, dw / 2, zd), (-dl / 2, dw / 2, zd),
                (-dl / 2, -dw / 2, zd)], post_every=2.5)
    # central chute through the portal down to the yard belt
    zc = max(2.6, 0.35 * height)
    m.box((1.4, 1.4, ztop - gh - zc), at=(0, 0, ztop - gh), origin='b', rot=(180, 0, 0), taper=(2.0, 2.0))
    m.box((1.5, 1.5, 0.5), at=(0, 0, zc - 0.5), origin='b', mat="dark")
    rg_c = girder_ring(d=slew_d, w=round(max(1.0, 0.16 * slew_d), 2), h=1.0, walkway=False)
    rg = b.add(rg_c, at=(0, 0, zd), name="ring_girder")
    sr_c = slew_ring(d=slew_d, height=0.9)
    b.attach(sr_c, to=rg, socket="top", name="slew_ring")
    # stair up the outside of the left frame
    run = round(min(1.15 * zd, base + 2.0), 2)
    ys = gauge / 2 + 0.63 * w + 0.75
    b.add(stairs(rise=round(zd, 2), run=run, width=0.9), at=(-run / 2 - 0.4, ys, 0), name="stairs")
    b.socket("slew", at=(0, 0, zd + sock(rg_c, "top").z + sock(sr_c, "top").z))
    b.socket("deck", at=(0, 0, zd))
    b.socket("chute", at=(0, 0, zc - 0.5))
    sm = sock(leg_c, "sill_mid")
    xe, ze = -(base / 2 + 1.1 * w), sm.z - 0.5 * max(0.8, 1.1 * w)
    for s in (-1, 1):                                     # coupling lugs on the rear sill ends
        for dy in (-0.32, 0.32):
            m.extrude([(xe + 0.05, ze - 0.4), (xe + 0.05, ze + 0.4), (xe - 0.35, ze + 0.28), (xe - 0.6, ze),
                       (xe - 0.35, ze - 0.28)], 0.08, plane='XZ', at=(0, s * gauge / 2 + dy, 0))
    b.commit("deck", m)
    b.socket("sill_end", at=(xe - 0.35, 0, ze))


@assembly("Tripper", show=[{}, dict(head_z=24.0, gauge=12.0, incline=17.0, clear=13.0, drawbar=5.0, drawbar_z=3.1)])
def tripper(b, head_z=18.0, gauge=9.0, incline=15.0, belt_w=1.4, clear=9.0, drop=3.5, load=False, drawbar=3.2,
            drawbar_z=2.6, head_free=3.5):
    """Tripper car / elevating conveyor bridge: the yard (or quay) belt is lifted off its idlers and climbs
    this travelling ramp to a head pulley high above the slew axis of a stacker, stacker-reclaimer or
    ship loader, where a P.Chute.Transfer drops the material onto the machine's boom belt.  A P.Conveyor
    on an underslung truss (P.Boom.Lattice), carried by two portal bents (P.Leg.Portal across the track
    on 2-wheel A.Bogie.CraneRail) and a low tail trolley on P.Wheel.CraneRail wheels; coupled behind the
    machine by two drawbars over the rails.  The last head_free metres before the slew axis are a slim
    cantilever (belt and chute only, no truss) so that the machine's superstructure can slew round it.
    ORIGIN: rail top, directly below the chute outlet (= the slew axis of the machine it feeds).  The
      ramp extends towards -X along the rails (y = +-gauge/2).
    Extent: x -(head_z-1.3)/tan(incline) - 2 .. +0.65 (belt_w+0.7), y +-(gauge/2 + 1.0),
      z 0 .. head_z + 0.75 (belt_w+0.7).
    Params: head_z (belt level at the head pulley above the rail), gauge, incline (degrees), belt_w,
      clear (distance from the slew axis back to the first bent: must clear the machine's portal and the
      slewing deck), drop (chute drop, head belt level down to ~0.9 m above the boom belt), load (burden
      on the belt), drawbar (length of the drawbars from the first bent forward to the machine's portal
      sill ends), drawbar_z (height of that sill), head_free (see above).
    Sockets: head (chute inlet), outlet (chute outlet, x=0), tail (belt top at the tail pulley),
      coupler_l / coupler_r (machine end of the drawbars)."""
    bw = float(belt_w)
    inc = radians(incline)
    tail_z = 1.3
    Lc = round((head_z - tail_z) / sin(inc), 2)
    cv_c = conveyor(length=Lc, belt_w=bw, incline=incline, legs=False, walkway=True, height=tail_z, load=load)
    ch_c = chute_transfer(w=round(bw + 0.7, 2), drop=round(drop, 2))
    hd, out = sock(cv_c, "head"), sock(ch_c, "outlet")
    x_tail, z_tail = -(hd.x + out.x), head_z - hd.z
    b.add(cv_c, at=(x_tail, 0, z_tail), name="conveyor")
    b.add(ch_c, at=(-out.x, 0, head_z), name="chute")
    g = conveyor_geom(bw)
    ti = tan(inc)

    def zbelt(x):
        return z_tail + (x - x_tail) * ti
    m = b.buf()
    # underslung truss from where the belt is 3.6 m up to head_free short of the slew axis
    td = round(_clamp(0.03 * Lc, 1.3, 2.2), 2)
    off = g["depth"] + 0.1 + td / 2
    xa = x_tail + (3.6 - tail_z) / ti
    xb = -float(head_free)
    pa = Vector((xa + off * sin(inc), 0, zbelt(xa) - off * cos(inc)))
    pb = Vector((xb + off * sin(inc), 0, zbelt(xb) - off * cos(inc)))
    tr_c = boom_lattice(length=round((pb - pa).length, 2), w0=round(bw + 0.5, 2), h0=td, w1=round(bw + 0.5, 2), h1=td,
                        align='top', tip='frame')
    b.add(tr_c, at=pa, rot=(0, -incline, 0), name="truss")
    ys = g["ys"]
    up = Vector((-sin(inc), 0, cos(inc))) * (td / 2 - 0.05)
    for s in (-1, 1):                                     # trim line along the top chords
        y = Vector((0, s * (bw / 2 + 0.25 + 0.14), 0))
        m.beam(pa + up + y, pb + up + y, 0.05, 0.4, mat="trim")
    for s in (-1, 1):                                     # low tail girders
        m.beam((x_tail - 0.3, s * ys, z_tail - g["depth"] - 0.15), (xa, s * ys, zbelt(xa) - g["depth"] - 0.15), 0.2, 0.3)
        # head cantilever: side girders beside the belt structure, within its depth
        m.beam((xb - 2.5, s * (ys + 0.22), zbelt(xb - 2.5) - 0.62), (-out.x - 0.3, s * (ys + 0.22), head_z - 0.62), 0.16,
               0.6)
    # bents
    xs = [-float(clear), -(clear + 0.52 * (-(x_tail) - clear))]
    lw = 0.8
    bg_c = bogie_cranerail(wheels=2)
    pz = sock(bg_c, "pivot").z
    for i, x in enumerate(xs):
        hcap = zbelt(x) - (off + td / 2) / cos(inc) - 0.1
        lp_c = leg_portal(height=round(hcap, 2), spread=gauge, w=lw, bogie_wheels=2, brace=hcap > 5.0)
        b.add(lp_c, at=(x, 0, 0), rot=(0, 0, 90), name="bent%d" % i)
        for s in (-1, 1):
            b.add(bg_c, at=(x, s * gauge / 2, sock(lp_c, "bogie_a").z - pz), name="bogie")
        if i == 0:                                        # drawbars over the rails to the machine's sills
            zc = sock(lp_c, "sill_mid").z - 0.4
            for s, k in ((1, "coupler_l"), (-1, "coupler_r")):
                p0, p1 = Vector((x + 0.5 * lw, s * gauge / 2, zc)), Vector((x + drawbar, s * gauge / 2, drawbar_z))
                m.beam(p0, p1, 0.25, 0.3)
                for p in (p0, p1):
                    m.cyl(0.24, 0.5, axis='Y', at=p, mat="metal", segs=8)
                b.socket(k, at=p1)
    # tail trolley
    wh_c = wheel_cranerail()
    zr = -sock(wh_c, "rail").z
    xt = x_tail + 0.8
    for s in (-1, 1):
        b.add(wh_c, at=(xt, s * gauge / 2, zr), name="tail_wheel")
        m.beam((xt, s * gauge / 2, zr + sock(wh_c, "top").z), (xt, s * (ys + 0.1), zbelt(xt) - g["depth"] - 0.1), 0.3, 0.3,
               up=(1, 0, 0))
    m.beam((xt, -gauge / 2, zr + sock(wh_c, "top").z + 0.12), (xt, gauge / 2, zr + sock(wh_c, "top").z + 0.12), 0.35, 0.3,
           up=(1, 0, 0))
    b.commit("structure", m)
    b.socket("head", at=(-out.x, 0, head_z))
    b.socket("outlet", at=(0, 0, head_z - drop))
    b.socket("tail", at=(x_tail, 0, z_tail))


# ==============================================================================================
# vehicles
# ==============================================================================================
def _crawler_base(b, twin, ring_d, height, front_x, front_y, rear_x, ring_h, stair_x, stair_run, steer=0.0):
    """Shared by the crawler machines: P.Substructure.Tripod on three A.Crawler.Twin groups, main
    P.SlewRing and the access stair between the front groups.  Returns the slew-ring top z."""
    tw_c = crawler_twin(**twin)
    sub_c = substructure_tripod(ring_d=ring_d, height=height, clear=round(sock(tw_c, "pivot").z, 3), front_x=front_x,
                                front_y=front_y, rear_x=rear_x, ring_h=ring_h)
    sub = b.add(sub_c, name="substructure")
    for k in ("support_fl", "support_fr", "support_r"):
        p = sock(sub_c, k)
        b.add(tw_c, at=(p.x, p.y, 0), rot=(0, 0, steer if k == "support_r" else 0), name="crawlers_" + k[8:])
    sr_c = slew_ring(d=ring_d, height=1.2)
    b.attach(sr_c, to=sub, socket="slew", name="slew_ring")
    b.add(stairs(rise=round(sock(sub_c, "slew").z - 0.05, 2), run=stair_run, width=1.0), at=(stair_x, 0, 0),
          rot=(0, 0, 180), name="stairs")
    return sock(sub_c, "slew").z + sock(sr_c, "top").z


def _discharge_boom(b, par, sup_c, length, belt_w, dslew, dluff, feed_from):
    """BWE: a slewing discharge boom (A.Boom.Conveyor) on a turret bracket behind the slewing deck, hung
    on rope stays from a swivel under the counterweight boom, fed by a deck conveyor that starts on the
    deck under the wheel boom's head pulley (x = feed_from) and climbs back to a chute over the
    discharge boom's tail.  Everything is parented to the slew empty `par` (superstructure space).
    Returns (boom tip position in superstructure space, discharge boom matrix)."""
    cu = sock(sup_c, "cw_under")
    top = sock(sup_c, "deck_top").z
    rear = sock(sup_c, "deck_rear").x
    xt = min(cu.x, rear - 3.7)                            # the slewing fork must clear the deck rear
    db_c = boom_conveyor(length=length, belt_w=belt_w)
    tail = sock(db_c, "tail")
    h0d = -2 * sock(db_c, "bottom_tip").z
    wd = belt_w + 1.3
    tr_c = slew_ring(d=2.8, height=0.6)
    m = b.buf()
    # gooseneck bracket from the deck rear down and back to the turret
    m.extrude([(rear - 0.02, top - 0.2), (rear - 0.02, -0.1), (rear - 0.9, -1.5), (xt - 1.9, -1.5), (xt - 1.9, -0.3),
               (rear - 1.0, -0.3), (rear - 0.5, top - 0.2)], 3.2, plane='XZ')
    m.cyl(1.7, 0.2, axis='Z', at=(xt, 0, -0.2), segs=12)
    b.add(tr_c, at=(xt, 0, -0.1), parent=par, name="discharge_turret")
    z_ring = -0.1 + sock(tr_c, "top").z
    hpin = h0d / 2 + 0.45
    # the boom TAIL (feed point) sits on the turret axis, so the pin is offset towards the deck
    back = b.rig(b.empty("arm_base", at=(xt, 0, z_ring), rot=(0, 0, 180), parent=par), name="arm_base")
    dp = b.joint("arm", "yaw", rot=(0, 0, dslew), parent=back, min=-75, max=75, rate=0.8)
    f = b.buf()
    f.cyl(1.45, 0.25, axis='Z', at=(0, 0, 0.13), segs=12)
    for s in (-1, 1):
        y = s * (wd / 2 + 0.55)
        f.extrude([(-tail.x - 1.5, 0.2), (-tail.x + 1.6, 0.2), (-tail.x + 0.45, hpin + 0.1), (-tail.x, hpin + 0.5),
                   (-tail.x - 0.45, hpin + 0.1)], 0.4, plane='XZ', at=(0, y, 0))
        f.cyl(0.42, 0.6, axis='Y', at=(-tail.x, y, hpin), mat="metal", segs=8)
    f.box((3.3, wd + 1.6, 0.2), at=(-tail.x, 0, 0.3))
    b.commit("discharge_fork", f, parent=dp)
    lp = b.empty("discharge_luff", at=(-tail.x, 0, hpin), rot=(0, -dluff, 0), parent=dp, size=1.0)
    b.add(db_c, parent=lp, name="discharge_boom")
    Mt = xform((-tail.x, 0, hpin), (0, -dluff, 0))
    Md = xform((xt, 0, z_ring), (0, 0, 180 + dslew)) @ Mt
    b.rig(b.empty("dust2", at=sock(db_c, "tip"), parent=lp), name="dust2")
    # hanger: swivel under the counterweight boom on the turret axis, one rope per chord to the boom
    H = Vector((xt, 0, cu.z - 0.5))
    m.cyl(0.55, 0.5, axis='Z', at=(xt, 0, cu.z - 0.25), mat="metal", segs=10)
    m.box((1.2, 5.0, 0.4), at=(xt, 0, cu.z + 0.1))
    for n in ("stay", "stay_tip"):
        p = sock(db_c, n)
        for s in (-1, 1):
            stay_between(b, (0, 0, H.z - z_ring), Mt @ (p + Vector((0, s * wd / 2, 0.15))), r=0.08, parent=dp, name="hanger")
    # deck conveyor: tail on the deck under the wheel boom's head pulley, head at a chute over the
    # discharge boom's tail on the turret axis
    g = conveyor_geom(belt_w)
    zt = (Md @ tail).z                                    # discharge belt level at the turret axis
    drop = 4.6                                            # hood above the slewing / luffing boom foot
    ch_c = chute_transfer(w=round(belt_w + 0.7, 2), drop=drop)
    out = sock(ch_c, "outlet")
    z_head = zt + 0.8 + drop
    x_head = xt + out.x                                   # the chute points to -X (rotated 180 deg)
    z_tail = top + g["depth"] + 0.04
    inc = round(degrees(atan((z_head - z_tail) / (feed_from - x_head))), 2)
    dc_c = conveyor(length=round((feed_from - x_head) / cos(radians(inc)) - 0.5, 2), belt_w=belt_w, incline=inc,
                    legs=False)
    hd = sock(dc_c, "head")
    # place by the head: conveyor runs towards -X (rot 180), head lands on the chute inlet
    b.add(dc_c, at=(x_head + hd.x, 0, z_head - hd.z), rot=(0, 0, 180), parent=par, name="deck_conveyor")
    b.add(ch_c, at=(x_head, 0, z_head), rot=(0, 0, 180), parent=par, name="discharge_chute")
    x0 = x_head + hd.x                                    # deck conveyor tail
    ti = tan(radians(inc))
    nsup = 4
    for i in range(nsup):                                 # trestles carrying the deck conveyor
        x = x0 - 3.0 - (hd.x - 4.0) * i / (nsup - 1)
        zb = z_head - hd.z + (x0 - x) * ti - g["depth"]
        if x > rear + 0.6 and zb - top > 0.3:
            for s in (-1, 1):
                m.beam((x, s * g["ys"], top), (x, s * g["ys"], zb), 0.16, 0.16, up=(1, 0, 0))
    for s in (-1, 1):                                     # cantilever struts over the turret
        m.beam((rear + 0.4, s * g["ys"], top), (x_head + 1.6, s * g["ys"], z_head - g["depth"] - 0.05), 0.2, 0.2)
        # loading skirts either side of the impact zone below the boom's head pulley
        ze = z_head - hd.z + g["edge_z"]
        m.box((2.6, 0.06, 0.5), at=(x0 - 1.1, s * (belt_w / 2 + 0.05), ze + 1.1 * ti), origin='b', rot=(0, inc, 0))
    b.commit("discharge_bracket", m, parent=par)
    return Md @ sock(db_c, "tip"), Md


@vehicle("BucketWheelExcavator", show=[{}, dict(luff=-12.5, slew=35.0, discharge_slew=-55.0)])
def bucket_wheel_excavator(b, luff=-4.0, slew=0.0, discharge_slew=15.0, discharge_luff=5.0, boom_length=40.0,
                           wheel_d=12.0, discharge_length=45.0, steer=0.0, tower_h=None, cw_length=None):
    """Bucket-wheel excavator, compact mine class (TAKRAF SRs 2000 / small 'Bagger': ~3 000 t, 12 m wheel,
    around 100 m long, 43 m high) for an open-cut lignite / overburden mine.
    Three twin crawler groups (A.Crawler.Twin: two in front, one steerable at the rear) carry a
    three-point substructure (P.Substructure.Tripod) with the main slew ring (P.SlewRing); on it turns
    the shared superstructure (A.Superstructure.Boom, boom='wheel'): luffing bucket-wheel boom, lattice
    pylon with back-struts, counterweight boom with machinery house and ballast, rope stays, operator cab
    hung beside the boom behind the wheel.  The wheel boom belt drops onto a deck conveyor at the slew
    axis, which climbs back to a transfer chute behind the deck, and a slewing discharge boom
    (A.Boom.Conveyor) on a turret under the counterweight boom loads the bench conveyor.
    ORIGIN: ground, on the main slew axis (centre of the crawler triangle).  +X = digging direction at
      slew=0.
    Size (defaults): 101 m long (x -57 .. +45), 30 m wide over the crawlers, 44 m high.
    Params: luff (wheel boom, degrees: -12.5 puts the wheel on the ground, +14 max), slew (superstructure,
      degrees about Z), discharge_slew (discharge boom relative to straight back; clamped to +-75),
      discharge_luff (-5 .. +12), boom_length, wheel_d, discharge_length, steer (rear crawler group,
      degrees), tower_h (pylon height above the deck; None = 0.75 boom_length), cw_length (counterweight
      boom; None = 0.65 boom_length).
    Rig: joints slew, boom (luff), wheel, arm (discharge boom relative to straight back, +-75); points tip (wheel
      centre), dust (cutting edge), dust2 (end of the discharge belt).
    Sockets: slew (top of the slew ring), wheel (wheel centre), wheel_bottom, wheel_front, discharge
      (belt discharge point at the discharge boom tip: put the bench conveyor hopper under it), cab,
      apex, load (same as discharge)."""
    zs = _crawler_base(b, dict(length=14.5, height=3.4, width=3.2, gauge=7.0), 10.0, 8.0, 6.0, 10.0, -11.0, 2.2,
                       16.2, 9.0, steer)
    par = b.joint("slew", "yaw", at=(0, 0, zs), rot=(0, 0, slew), min=-110, max=110, rate=0.8)
    sup_c = superstructure_boom(boom='wheel', boom_length=boom_length, wheel_d=wheel_d, belt_w=1.8, luff=luff,
                                cw_length=round(0.65 * boom_length, 1) if cw_length is None else cw_length,
                                cw_z=15.0, tower_h=round(0.75 * boom_length, 1) if tower_h is None else tower_h,
                                deck_front=5.0, deck_rear=8.5, deck_w=10.0, cab='boom', hopper=False,
                                luff_down=12.5, pivot_clear=1.3)
    b.add(sup_c, parent=par, name="superstructure")
    tip, Md = _discharge_boom(b, par, sup_c, discharge_length, 1.8, _clamp(discharge_slew, -75.0, 75.0),
                              discharge_luff, feed_from=1.0)
    b.socket("slew", at=(0, 0, zs))
    for name, src in (("wheel", "boom_tip"), ("wheel_bottom", "wheel_bottom"), ("wheel_front", "wheel_front"),
                      ("cab", "cab"), ("apex", "apex")):
        b.socket(name, at=sock(sup_c, src), parent=par)
    b.socket("discharge", at=tip, parent=par)
    b.socket("load", at=tip, parent=par)


def _rail_machine(b, sup_c, slew, gauge, base, height, slew_d, bogie_wheels, trip, incline, belt_w):
    """Shared by the rail-mounted machines: portal + slewed superstructure + optional tripper.
    Returns (slew empty, slew-ring top z)."""
    por_c = portal_slew(gauge=gauge, base=base, height=height, slew_d=slew_d, bogie_wheels=bogie_wheels)
    b.add(por_c, name="portal")
    zs = sock(por_c, "slew").z
    lim = dict(min=-110, max=110) if trip else {}
    par = b.joint("slew", "yaw", at=(0, 0, zs), rot=(0, 0, slew), rate=0.9, **lim)
    b.add(sup_c, parent=par, name="superstructure")
    if trip:
        # first bent: clear of the portal's bogie trains and of the slewing deck / cab (radius about
        # deck_front + 4 at +-110 deg of slew)
        end = -coll_bounds(por_c)[0].x                    # rear end of the portal (bogie buffers)
        tb = coll_bounds(bogie_cranerail(wheels=2))[1].x  # half length of a tripper bogie
        clear = round(max(end + 1.5 + tb, 0.9 * (sock(sup_c, "deck_front").x + 4.0) + 2.5), 2)
        sill = sockets(por_c)["sill_end"].translation
        tr_c = tripper(head_z=round(zs + sock(sup_c, "feed").z, 2), gauge=gauge, incline=incline, belt_w=belt_w,
                       clear=clear, drop=round(sock(sup_c, "feed").z - sock(sup_c, "boom_feed").z - 1.5, 2),
                       drawbar=round(clear + sill.x, 2), drawbar_z=round(sill.z, 2))
        b.add(tr_c, name="tripper")
        b.socket("feed_tail", at=sock(tr_c, "tail"))
    b.socket("slew", at=(0, 0, zs))
    b.socket("rail_l", at=(0, gauge / 2, 0))
    b.socket("rail_r", at=(0, -gauge / 2, 0))
    b.socket("yard_belt", at=sock(por_c, "chute"))
    for name, src in (("boom_tip", "boom_tip"), ("cab", "cab"), ("apex", "apex"), ("cw_tip", "cw_tip")):
        b.socket(name, at=sock(sup_c, src), parent=par)
    return par, zs


@vehicle("StackerReclaimer", show=[{}, dict(luff=-10.0, slew=-100.0), dict(luff=10.0, slew=0.0, tripper=False)])
def stacker_reclaimer(b, luff=2.0, slew=70.0, boom_length=45.0, wheel_d=8.0, gauge=9.0, tripper=True, tower_h=None,
                      cw_length=None):
    """Rail-mounted bucket-wheel stacker-reclaimer for a coal / ore stockyard (typical 45 m boom, 8 m
    wheel, 9 m rail gauge, about 1 000 t).  The SAME slewing superstructure as the bucket-wheel excavator
    (A.Superstructure.Boom, boom='wheel': bucket-wheel boom, pylon, counterweight boom, stays) - here on
    a rail portal (A.Portal.Slew on four A.Bogie.CraneRail) instead of crawlers, with the pylon at the
    deck front and an A.Tripper trailing behind that lifts the yard belt up to the slew axis for
    stacking; reclaimed material drops through the central chute of the portal onto the yard belt.
    ORIGIN: rail top on the slew axis (centre of the portal; NOT the centre of the bounding box when the
      tripper is fitted).  Rails along X; boom at slew=0 points +X (travel position), the tripper trails
      towards -X.
    Size (defaults, slew 0): portal 13.5 x 12 m, wheel reach 47.5 m from the slew axis, counterweight
      radius 26 m, 38 m high; the tripper trails 70 m behind the slew axis.
    Params: luff (degrees; -12 = wheel near rail level, +12 max), slew (degrees; +-110 of the travel
      direction with the tripper fitted, unlimited without), boom_length, wheel_d, gauge, tripper (bool),
      tower_h (pylon height above the deck; None = 0.55 boom_length), cw_length (None = 0.5 boom_length).
    Rig: joints slew, boom, wheel; points tip (wheel centre), dust (cutting edge).
    Sockets: slew, rail_l, rail_r, yard_belt (bottom of the central chute), feed_tail (tripper tail,
      where the yard belt enters; only with tripper), boom_tip (wheel centre), wheel_bottom, cab, apex,
      cw_tip."""
    sup_c = superstructure_boom(boom='wheel', boom_length=boom_length, wheel_d=wheel_d, belt_w=1.4, luff=luff,
                                cw_length=round(0.5 * boom_length, 1) if cw_length is None else cw_length,
                                tower_h=round(0.55 * boom_length, 1) if tower_h is None else tower_h,
                                tower_x=4.5, struts=False, deck_front=6.8, deck_rear=5.0, deck_w=10.0, cab='boom',
                                feed_h=4.6, luff_up=12.0)
    par, zs = _rail_machine(b, sup_c, slew, gauge, 9.0, 7.0, 7.0, 4, tripper, 15.0, 1.4)
    b.socket("wheel_bottom", at=sock(sup_c, "wheel_bottom"), parent=par)


@vehicle("Stacker", show=[{}, dict(luff=-6.0, slew=-90.0)])
def stacker(b, luff=10.0, slew=75.0, boom_length=38.0, gauge=8.0, tripper=True, load=True, tower_h=None,
            cw_length=None):
    """Rail-mounted slewing / luffing boom stacker for a stockyard (no bucket wheel): the shared
    superstructure in its light form - plain conveyor boom, short pylon, compact ballast arm without a
    machinery house (A.Superstructure.Boom, boom='conveyor', house=False) - on a low rail portal
    (A.Portal.Slew), fed by an A.Tripper from the yard belt; it builds the stockpiles beside the track.
    ORIGIN: rail top on the slew axis (NOT the centre of the bounding box when the tripper is fitted).
      Rails along X; boom at slew=0 points +X, tripper trails to -X.
    Size (defaults): boom reach 38 m, counterweight radius 11 m, 26 m high, portal 12.5 x 9.7 m, tripper
      trailing 57 m behind the slew axis.
    Params: luff (degrees, -8 .. +16), slew (degrees; +-110 with the tripper fitted), boom_length, gauge,
      tripper (bool), load (burden on the boom belt), tower_h (pylon height above the deck; None = 0.4
      boom_length), cw_length (ballast arm; None = 0.3 boom_length).
    Rig: joints slew, boom; point tip (belt discharge).
    Sockets: slew, rail_l, rail_r, yard_belt, feed_tail (with tripper), boom_tip (belt discharge point =
      where the pile grows), cab, apex, cw_tip."""
    sup_c = superstructure_boom(boom='conveyor', boom_length=boom_length, belt_w=1.4, luff=luff,
                                cw_length=round(0.3 * boom_length, 1) if cw_length is None else cw_length,
                                tower_h=round(0.4 * boom_length, 1) if tower_h is None else tower_h,
                                tower_x=4.5, struts=False, deck_front=6.8, deck_rear=4.5, deck_w=9.0, cab='deck',
                                load=load, house=False, hopper=False, luff_down=8.0, luff_up=16.0)
    _rail_machine(b, sup_c, slew, gauge, 8.0, 5.5, 6.0, 4, tripper, 15.0, 1.4)


@vehicle("ShipLoader", show=[{}, dict(luff=14.0, slew=0.0, tripper=False)])
def ship_loader(b, luff=3.0, slew=90.0, boom_length=40.0, gauge=12.0, spout_drop=12.0, tripper=True, height=13.0,
                tower_h=None, cw_length=None):
    """Travelling ship loader for a bulk export quay: slewing, luffing conveyor boom with a telescopic
    loading spout (P.Spout.Loader) at the tip, on a high rail portal (A.Portal.Slew, 8-wheel bogies),
    fed by an A.Tripper from the quay conveyor.  Same kit as the stacker and the stacker-reclaimer
    (A.Superstructure.Boom, boom='conveyor').  (Slewing type only: the boom does not shuttle.)
    ORIGIN: quay rail top on the slew axis (NOT the centre of the bounding box when the tripper is
      fitted).  Rails along X (parallel to the quay edge); at the default slew=90 the boom reaches out
      over the ship towards +Y; the tripper trails towards -X.
    Size (defaults): portal 21 x 15 m, boom pivot 20 m above the quay (clears the hatch coamings of a
      panamax bulk carrier in ballast), outreach 40 m from the slew axis (42 m to the spout outlet),
      38 m high, spout hanging 12 m below the boom tip, tripper trailing 76 m behind the slew axis.
    Params: luff (degrees, -6 .. +16; the spout stays vertical), slew (degrees; 0 = boom stowed along the
      quay; +-110 with the tripper fitted), boom_length, gauge, spout_drop, tripper (bool), height (rail
      to the portal platform; 13 for panamax, 16-17 for capesize), tower_h (None = 0.5 boom_length),
      cw_length (None = 0.42 boom_length).
    Rig: joints slew, boom, spout (up: + pulls the telescopic spout up; spout2 = its middle tube, half as far);
      point tip (spoon mouth).
    Sockets: slew, rail_l, rail_r, yard_belt, feed_tail (with tripper), boom_tip, spout (spout outlet:
      the point over the ship's hatch), load (same), cab, apex, cw_tip."""
    sup_c = superstructure_boom(boom='conveyor', boom_length=boom_length, belt_w=1.4, luff=luff,
                                cw_length=round(0.42 * boom_length, 1) if cw_length is None else cw_length,
                                tower_h=round(0.5 * boom_length, 1) if tower_h is None else tower_h,
                                tower_x=4.5, struts=False, deck_front=6.8, deck_rear=4.5, deck_w=9.0, cab='boom',
                                hopper=False, feed_h=4.4, luff_down=6.0, luff_up=16.0, tip=False)
    par, zs = _rail_machine(b, sup_c, slew, gauge, 12.0, height, 7.0, 8, tripper, 17.0, 1.4)
    sp_c = spout_loader(drop=spout_drop, d=1.6)
    tip = sock(sup_c, "boom_tip")
    tip = tip + Vector((0.3, 0, 0))                      # the belt throws forward into the hood
    # carried by the boom tip, always hanging straight down
    lv = b.rig(b.empty("spout_level", at=tip, parent=par), name="spout_level", mount="boom", aim="horizon")
    b.add(sp_c, parent=lv, name="spout")
    b.socket("spout", at=tip + sock(sp_c, "outlet"), parent=par)
    b.socket("load", at=tip + sock(sp_c, "outlet"), parent=par)


@vehicle("Spreader", show=[{}, dict(luff=4.0, slew=-60.0, bridge_slew=25.0)])
def spreader(b, luff=12.0, slew=40.0, bridge_slew=0.0, boom_length=55.0, bridge_length=42.0, tower_h=None,
             cw_length=None):
    """Crawler-mounted overburden spreader (dump-side machine of an open-cut mine, compact class like a
    TAKRAF A2RsB 5000: 55 m discharge boom, about 110 m over both booms).  The same three-point crawler
    substructure as the bucket-wheel excavator (P.Substructure.Tripod on 3 x A.Crawler.Twin, smaller)
    and the same slewing superstructure as the stacker-reclaimer (A.Superstructure.Boom,
    boom='conveyor', pylon at the deck front): long luffing discharge boom, pylon, counterweight boom,
    stays.  It is fed by a receiving bridge (A.Boom.Conveyor) that climbs from a small twin-crawler
    support car with a receiving hopper (P.Hopper.Feed; the bench conveyor's tripper delivers into it)
    to a transfer chute (P.Chute.Transfer) over the slew axis; the bridge head hangs from a swivel on
    the slew axis under the counterweight boom, so the superstructure can slew over it.
    ORIGIN: ground, on the main slew axis.  +X = discharge boom direction at slew=0; the receiving bridge
      comes in from -X at bridge_slew=0.
    Size (defaults, slew 0): about 100 m long (x -45 .. +54), 23 m wide over the crawlers, 40 m high.
    Params: luff (discharge boom, degrees, 0 .. +14), slew (superstructure, degrees), bridge_slew
      (direction of the receiving bridge about the slew axis, degrees from straight back; keep
      |slew - bridge_slew| <= 100), boom_length, bridge_length, tower_h (pylon height above the deck;
      None = 0.5 boom_length), cw_length (None = 0.42 boom_length).
    Rig: joints slew (keep |slew - arm| <= 100), boom, arm (receiving bridge about the slew axis); point tip.
    Sockets: slew, discharge (belt discharge point at the boom tip = crest of the dump), load (same),
      feed (rim centre of the receiving hopper on the support car: the bench tripper delivers here),
      cab, apex."""
    zs = _crawler_base(b, dict(length=10.0, height=2.5, width=2.2, gauge=5.0), 8.0, 7.0, 5.0, 8.0, -9.0, 2.0, 14.0, 8.0)
    par = b.joint("slew", "yaw", at=(0, 0, zs), rot=(0, 0, slew), min=-75, max=75, rate=0.8)
    sup_c = superstructure_boom(boom='conveyor', boom_length=boom_length, belt_w=1.8, luff=luff,
                                cw_length=round(0.42 * boom_length, 1) if cw_length is None else cw_length,
                                tower_h=round(0.5 * boom_length, 1) if tower_h is None else tower_h,
                                tower_x=4.5, struts=False, deck_front=6.8, deck_rear=6.0, deck_w=10.0, cab='deck',
                                load=True, hopper=False, feed_h=6.0, luff_down=4.0, cw_clear=3.4)
    b.add(sup_c, parent=par, name="superstructure")
    # receiving bridge: fixed to the ground side (does not slew with the superstructure)
    br = b.joint("arm", "yaw", rot=(0, 0, bridge_slew), min=-25, max=25, rate=0.4)
    rb_c = boom_conveyor(length=bridge_length, belt_w=1.8, load=True)
    z_head = zs + sock(sup_c, "feed").z                   # belt level at the bridge head
    ch_c = chute_transfer(w=2.5, drop=round(sock(sup_c, "feed").z - sock(sup_c, "boom_feed").z - 1.5, 2))
    tip, tail = sock(rb_c, "tip"), sock(rb_c, "tail")
    car_c = crawler_twin(length=7.0, height=1.8, width=1.4, gauge=4.0)
    zp = sock(car_c, "pivot").z
    zf = zp + 3.2                                         # bridge foot pin above ground
    x_head = -sock(ch_c, "outlet").x
    th = asin(_clamp((z_head - zf - tip.z) / tip.x, -0.5, 0.5))
    th = asin(_clamp((z_head - zf - tip.z * cos(th)) / tip.x, -0.5, 0.5))
    xf = x_head - (tip.x * cos(th) - tip.z * sin(th))
    lp = b.empty("bridge_luff", at=(xf, 0, zf), rot=(0, -degrees(th), 0), parent=br, size=1.0)
    b.add(rb_c, parent=lp, name="bridge_boom")
    b.add(ch_c, at=(x_head, 0, z_head), parent=br, name="feed_chute")
    b.add(car_c, at=(xf, 0, 0), parent=br, name="support_car")
    Mr = xform((xf, 0, zf), (0, -degrees(th), 0))
    tl = Mr @ tail
    m = b.buf()
    wd = 1.8 + 1.3
    # receiving hopper standing on a platform on the support car, straddling the bridge foot
    hs = 5.0
    zg = zp + 1.0
    m.cyl(1.0, 0.5, axis='Z', at=(xf, 0, zp + 0.25), segs=10)
    m.box((hs + 0.6, hs + 0.6, 0.5), at=(tl.x, 0, zp + 0.75))
    for s in (-1, 1):
        y = s * (wd / 2 + 0.55)
        m.extrude([(xf - 1.3, zp + 0.9), (xf + 1.3, zp + 0.9), (xf + 0.45, zf + 0.1), (xf, zf + 0.5), (xf - 0.45, zf + 0.1)],
                  0.4, plane='XZ', at=(0, y, 0))
        m.cyl(0.4, 0.6, axis='Y', at=(xf, y, zf), mat="metal", segs=8)
    oz = round(tl.z + 2.1 - zg, 2)
    hp_c = hopper_feed(size=hs, height=round(oz + 2.7, 2), outlet_z=oz, grizzly=False)
    b.add(hp_c, at=(tl.x, 0, zg), parent=br, name="feed_hopper")
    m.box((1.0, 1.0, 1.6), at=(tl.x, 0, tl.z + 0.5), origin='b')          # spout down between the foot lugs
    m.box((1.1, 1.1, 0.25), at=(tl.x, 0, tl.z + 0.4), origin='b', mat="dark")
    # bridge head: hung from a swivel on the slew axis under the counterweight boom
    hang = zs + sock(sup_c, "hang").z
    m.cyl(0.5, 0.5, axis='Z', at=(0, 0, hang - 0.25), mat="metal", segs=10)
    m.beam((0, -wd / 2 - 0.2, hang - 0.6), (0, wd / 2 + 0.2, hang - 0.6), 0.35, 0.3, up=(1, 0, 0))
    m.box((0.3, 0.3, 0.5), at=(0, 0, hang - 0.75), origin='b')
    st = sock(rb_c, "stay_tip")
    for s in (-1, 1):
        p = Mr @ (st + Vector((-0.2, s * wd / 2, 0.1)))
        stay_between(b, (0, s * wd / 2, hang - 0.6), p, r=0.09, parent=br, name="bridge_hanger")
    b.commit("bridge_support", m, parent=br)
    # the swivel's seat: a cross beam between the counterweight boom's bottom chords (slews with it)
    sg = b.buf()
    sg.beam((0, -2.6, sock(sup_c, "hang").z + 0.15), (0, 2.6, sock(sup_c, "hang").z + 0.15), 0.5, 0.35, up=(1, 0, 0))
    b.commit("hanger_seat", sg, parent=par)
    b.socket("slew", at=(0, 0, zs))
    b.socket("discharge", at=sock(sup_c, "boom_tip"), parent=par)
    b.socket("load", at=sock(sup_c, "boom_tip"), parent=par)
    b.socket("cab", at=sock(sup_c, "cab"), parent=par)
    b.socket("apex", at=sock(sup_c, "apex"), parent=par)
    b.socket("feed", at=Vector((tl.x, 0, zg)) + sock(hp_c, "top"), parent=br)
