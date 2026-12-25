# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "mujoco"]
# ///
"""La pila de piezas: se sueltan adentro de la caja y un motor de física (MuJoCo) las deja caer y rodar.

Solo existe en el simulador. En la celda de verdad la pila la hace quien vacía el material en la caja.
"""
import sys

import mujoco
import numpy as np

from pieza import CAJA, MASA, TRAMOS, marco_de_eje

M = 0.001  # MuJoCo trabaja en metros


def _cuat(R):
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, R.flatten())
    return q


def _modelo(poses):
    (cx, cy), (lx, ly, lz), z0 = CAJA["centro"], CAJA["interior"], CAJA["piso_z"]
    g = 10.0  # grueso de las paredes; suben de más para que nada se salga al soltar
    pared = lambda x, y, sx, sy: f'<geom type="box" pos="{x*M} {y*M} {(z0+400)*M}" size="{sx*M} {sy*M} {400*M}"/>'
    cuerpos = []
    for T in poses:
        q, p = _cuat(T[:3, :3]), T[:3, 3] * M
        geos = "".join(f'<geom type="cylinder" size="{r*M} {(b-a)/2*M}" pos="0 0 {(a+b)/2*M}" mass="{MASA/1000*r*r*(b-a)/sum(k[0]**2*(k[2]-k[1]) for k in TRAMOS)}"/>' for r, a, b in TRAMOS)
        cuerpos.append(f'<body pos="{p[0]} {p[1]} {p[2]}" quat="{q[0]} {q[1]} {q[2]} {q[3]}"><freejoint/>{geos}</body>')
    return mujoco.MjModel.from_xml_string(f"""<mujoco><option timestep="0.002" cone="elliptic"/>
      <default><geom friction="0.35 0.005 0.0005" solref="0.006 1"/></default><worldbody>
      <geom type="box" pos="{cx*M} {cy*M} {(z0-10)*M}" size="{lx*M} {ly*M} {10*M}"/>
      {pared(cx - lx/2 - g, cy, g, ly)}{pared(cx + lx/2 + g, cy, g, ly)}{pared(cx, cy - ly/2 - g, lx, g)}{pared(cx, cy + ly/2 + g, lx, g)}
      {''.join(cuerpos)}</worldbody></mujoco>""")


def asentar(poses, segundos=1.5, empujon=0.0, semilla=0):
    """Deja que la física acomode las piezas y devuelve sus poses. Se usa al llenar y después de sacar cada una.

    Con `empujon` (m/s) cada pieza arranca con una velocidad al azar: es la garra cerrada revolviendo la pila.
    """
    if not len(poses):
        return []
    m = _modelo(poses)
    d = mujoco.MjData(m)
    if empujon:
        d.qvel[:] = np.random.default_rng(semilla).normal(0, empujon, m.nv) * np.tile([1, 1, 0.8, 6, 6, 6], len(poses))
    for _ in range(int(segundos / m.opt.timestep)):
        mujoco.mj_step(m, d)
    fin = []
    for i in range(1, m.nbody):
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = d.xmat[i].reshape(3, 3), d.xpos[i] / M
        fin.append(T)
    return fin


def llenar(n, semilla=1):
    """n piezas soltadas por tandas, con posición y giro al azar."""
    azar, (cx, cy), (lx, ly, _) = np.random.default_rng(semilla), CAJA["centro"], CAJA["interior"]
    poses, tanda = [], 15
    while len(poses) < n:
        for k in range(min(tanda, n - len(poses))):
            eje = azar.normal(size=3) * [1, 1, 0.35]
            T = np.eye(4)
            T[:3, :3] = marco_de_eje(eje)
            # cada una nace en su propio nivel: así ninguna empieza encimada con otra
            T[:3, 3] = [cx + azar.uniform(-1, 1) * (lx / 2 - 75), cy + azar.uniform(-1, 1) * (ly / 2 - 75), 260 + 45 * k]
            poses.append(T)
        poses = asentar(poses, 1.1)
    return asentar(poses, 0.8)


def error_real(h, piezas):
    """Contra la pila de verdad (solo existe en el simulador): cuál es, qué tan lejos en el agarre y cuántos grados."""
    d = [np.linalg.norm(np.cross(h.centro - T[:3, 3], T[:3, 2])) + 0.3 * abs((h.centro - T[:3, 3]) @ T[:3, 2]) for T in piezas]
    i = int(np.argmin(d))
    T = piezas[i]
    delta = h.centro - T[:3, 3]
    return i, float(np.linalg.norm(np.cross(delta, T[:3, 2]))), float(delta @ T[:3, 2]), float(np.degrees(np.arccos(np.clip(abs(h.eje @ T[:3, 2]), 0, 1)))), bool(h.eje @ T[:3, 2] > 0)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    pila = llenar(n)
    z = np.array([T[2, 3] for T in pila]) - CAJA["piso_z"]
    inclina = np.degrees(np.arcsin(np.abs([T[2, 2] for T in pila])))
    print(f"{n} piezas de {MASA:.0f} g: {n*MASA/1000:.1f} kg en la caja")
    print(f"altura del eje sobre el piso: de {z.min():.0f} a {z.max():.0f} mm")
    print(f"inclinación: mediana {np.median(inclina):.0f}°, máxima {inclina.max():.0f}°")
