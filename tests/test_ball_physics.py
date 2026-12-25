"""Los botes: una pelota nunca sale de un bote más rápida de lo que llegó, un
toque suave sale suave en cualquier ángulo y, tras el punto, sigue su camino."""
import math
import random

import pytest

from animalinux.sports import base
from animalinux.sports.base import rebound
from animalinux.sports.basket import Basket
from animalinux.sports.football import Football
from animalinux.sports.pingpong import PingPong
from animalinux.sports.tennis import Tennis
from animalinux.sports.volley import Volley

from test_racket_sports import _match, _rally


@pytest.fixture(autouse=True)
def _restore_time():
    real = base.time.monotonic
    yield
    base.time.monotonic = real


def _speed(b):
    return math.hypot(b.vx, b.vy)


def test_no_bounce_adds_speed_whatever_the_spin():
    rnd = random.Random(5)
    for _ in range(4000):
        a = rnd.uniform(0, 2 * math.pi)
        nx, ny = math.cos(a), math.sin(a)
        vx, vy, w = (rnd.uniform(-30, 30) for _ in range(3))
        x, y, _w = rebound(vx, vy, w, nx, ny, rnd.uniform(.2, .95), rnd.uniform(0, 2), rnd.choice((.4, .55, 2 / 3)))
        assert math.hypot(x, y) <= math.hypot(vx, vy) + 1e-9
        if vx * nx + vy * ny < 0:
            assert x * nx + y * ny > 0                      # y siempre se separa de la superficie


def test_bounce_is_like_the_real_thing():
    # sin girar: sale más baja, algo más lenta y rodando hacia delante
    vx, vy, w = rebound(10, 8, 0, 0, -1, .8, .4)
    assert vy == pytest.approx(-6.4) and 6 < vx < 10 and w > 0
    # la que ya rueda (liftada) casi no pierde; la cortada se frena mucho más
    lift, cut = rebound(10, 8, 10, 0, -1, .8, .4)[0], rebound(10, 8, -10, 0, -1, .8, .4)[0]
    assert lift == pytest.approx(10) and cut < vx
    # contra una pared a la derecha vuelve hacia la izquierda y conserva la altura del golpe
    vx, vy, _w = rebound(12, -3, 0, -1, 0, .7, .4)
    assert vx == pytest.approx(-8.4) and -3 <= vy < 0


def _serve(m, q, height):
    """Saca tú con fuerza q → (velocidades en cada bote, sitio del 2.º bote, resultado)."""
    m.state, m.server, m.server_team = "rally", "you", "you"
    m.points_log.clear()
    m.second = True                                         # en tenis, que una falta sea punto
    b = m.ball
    b.x, b.y, b.vx, b.vy, b.w = m.you_serve_x(), m.surf_y - height, 0.0, 0.0, 0.0
    m._ai = lambda team: None
    m._serve_shot("you", q)
    m._ai_off = True
    start, seen, land = _speed(b), [], None
    for _ in range(400):
        before = _speed(b)
        n, stage = m.bounces, m.serve_stage
        m.mouse = None
        m.update(0.0)
        if m.state != "rally" or m.bounces != n or m.serve_stage != stage:
            seen.append((before + m.g, _speed(b)))
        if m.bounces:
            land = b.x
            break
        if m.state != "rally":
            break
    return start, seen, land


@pytest.mark.parametrize("cls", [PingPong, Tennis])
def test_serve_never_speeds_up_on_the_bounce(cls):
    """En ping-pong la pelota se relanzaba al botar en tu lado: salía hasta
    casi el doble de rápida que como llegó."""
    m = _match(cls)
    good = tried = 0
    for part in (0.05, 0.3, 0.6, 1.0):                      # a lo alto del lanzamiento
        for q in (0.4, 0.5, 0.6, 0.75, 0.85):
            for _ in range(4):
                _start, seen, land = _serve(m, q, m.toss_base() + m.toss_h() * part)
                assert seen and all(after <= before + 1e-6 for before, after in seen)
                tried += 1
                good += land is not None and m.net_x < land <= m.x_hi
    assert good >= tried * 0.9                              # y los saques normales entran


@pytest.mark.parametrize("cls", [PingPong, Tennis])
def test_serve_strength_is_what_you_push(cls):
    """Un toque flojo nunca sale más rápido que uno fuerte (en tenis salía a
    más del doble) y, a la altura que sea, flojo no llega y a lo bruto va fuera."""
    m = _match(cls)
    for part in (0.05, 0.4, 0.75, 1.0):
        h = m.toss_base() + m.toss_h() * part
        v = {q: sum(_serve(m, q, h)[0] for _ in range(8)) / 8 for q in (0.1, 0.35, 0.6, 0.85)}
        assert max(v[0.1], v[0.35]) < v[0.85] and v[0.35] <= v[0.6] * 1.02 <= v[0.85] * 1.04, (part, v)
        assert v[0.85] <= m.MAX_BALL * m.S * 1.05
        assert _serve(m, 0.1, h)[2] is None and _serve(m, 1.05, h)[2] is None


@pytest.mark.parametrize("cls", [PingPong, Tennis])
def test_soft_touch_stays_soft_at_every_angle(cls):
    m = _match(cls)
    cap = m.MAX_BALL * m.S * m.YOU_CAP
    b = m.ball
    for tilt in range(-75, 76, 15):
        for back in (0.05, 0.2, 0.4):
            _rally(m, "pets")
            m.bounces = 1
            b.x, b.y, b.vx, b.vy, b.w = m.net_x - m.W * back, m.net_top - 10, -6.0, 1.0, 0.0
            m.you_tilt = tilt
            m.mouse, m.mvx, m.mvy = (b.x - 4, b.y), 6.0, 0.0
            if not m._paddle_hit(b):
                continue
            far = m.net_x + (m.x_hi - m.net_x) * 0.5 - b.x
            least = math.sqrt(m.g * far)                    # lo mínimo para llegar a media mesa rival
            assert _speed(b) <= min(cap, max(16.0, least * 1.25)) + 1e-6, (tilt, back, _speed(b))
            assert _speed(b) < cap * 0.97 or least > cap * 0.8


@pytest.mark.parametrize("cls", [PingPong, Tennis, Volley, Football, Basket])
def test_ball_keeps_bouncing_after_the_point(cls):
    """Antes se congelaba en el aire (o pegada a la pared) lo que durara la
    celebración."""
    m = _match(cls)
    clock = [100.0]
    base.time.monotonic = lambda: clock[0]
    if cls is Basket:
        m.owner = None
    m.hitter = "you"
    b = m.ball
    b.held = False
    b.r = min(b.r, 20)
    b.x, b.y, b.vx, b.vy, b.w = m.W - b.r - 40, m.H * 0.35, 14.0, 0.0, 0.0
    m.pause_until = 200.0
    energy, xs, ys = [], [], []
    for _ in range(260):
        clock[0] += base.TICK_MS / 1000
        m._tick()
        xs.append(b.x)
        ys.append(b.y)
        energy.append(_speed(b) ** 2 / 2 + m.g * (m.F - b.y))
        assert b.r - 1 <= b.x <= m.W - b.r + 1 and b.y <= m.F - b.r + 1
    if cls is not Basket:                                   # (allí lo para antes el tablero)
        top = xs.index(max(xs))
        assert xs[top] > m.W - b.r - 6 and min(xs[top:]) < m.W - b.r - 40      # rebotó en la pared
    assert max(ys) > m.H * 0.6                              # y cayó
    # la energía solo baja (medio tick de margen por cómo se suma la gravedad)
    assert all(e2 <= e1 + 14 * m.g + 1 for e1, e2 in zip(energy, energy[1:]))
    assert energy[-1] < energy[0] * 0.75
