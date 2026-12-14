"""Lo que gasta la app: se mide de verdad (CPU sube si trabaja, RAM > 0)."""
import sys
import time

import pytest

from animalinux.core.selfusage import Usage


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="lee /proc")
def test_measures_cpu_and_memory_of_this_process():
    u = Usage()
    pct, mb = u.sample()
    assert pct is None and mb > 5
    end = time.monotonic() + 0.4
    while time.monotonic() < end:          # trabajar un poco
        sum(i * i for i in range(2000))
    pct, mb = u.sample()
    assert 30 < pct < 250 and mb > 5
