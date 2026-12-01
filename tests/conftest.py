import warnings

import pytest
from rocketsim.presets import teknofest_reference
from rocketsim.simulate import simulate


@pytest.fixture(scope="session")
def flight():
    """Referans roketin gerçek uçuşu (tüm testlerde ortak, bir kez hesaplanır)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # motor dosyasındaki bilinen tekrar uyarısı
        return simulate(teknofest_reference())
