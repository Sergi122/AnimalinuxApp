"""Lo que gasta la app: se mide de verdad (CPU sube si trabaja, RAM > 0), en Linux y en Windows."""
import time

from animalinux.core.selfusage import Usage


def test_measures_cpu_and_memory_of_this_process():
    u = Usage()
    pct, mb = u.sample()
    assert pct is None and mb > 5
    start, cpu = time.monotonic(), time.process_time()
    while time.monotonic() < start + 0.4:  # trabajar un poco
        sum(i * i for i in range(2000))
    pct, mb = u.sample()
    # lo que de verdad le tocó: en un equipo muy ocupado puede ser bastante menos del 100 %
    real = (time.process_time() - cpu) / (time.monotonic() - start) * 100
    assert real * 0.7 < pct < 250 and mb > 5
