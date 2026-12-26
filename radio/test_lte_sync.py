"""Pruebas deterministas sin dispositivos."""
import unittest

import numpy as np

if __package__:
    from .lte_sync import detect, fixture, sss
else:
    from lte_sync import detect, fixture, sss


class SyncTest(unittest.TestCase):
    def test_noise(self):
        # SNR de 6 dB sobre simbolos activos y fase arbitraria.
        rng = np.random.default_rng(412)
        for pci in (0, 1, 2, 137, 502, 503):
            for duplex, offset in [('FDD', 146), ('TDD', 421)]:
                for half in (0, 1):
                    delay = int(rng.integers(1, 500))
                    x = np.pad(fixture(pci, duplex, half, delay), (0, 64))
                    r, i = rng.normal(size=(2, len(x)))
                    noisy = x * np.exp(1.2j) + (r + 1j * i) / np.sqrt(8)
                    self.assertEqual(detect(noisy), (pci, duplex, half, delay + offset))

    def test_negative(self):
        # Rechaza silencio, ruido sin senal y recortes de ambos extremos.
        rng = np.random.default_rng(731)
        self.assertIsNone(detect(np.zeros(2048)))
        for _ in range(32):
            self.assertIsNone(detect(rng.normal(size=2048) + 1j * rng.normal(size=2048)))
        for duplex in ('FDD', 'TDD'):
            x = fixture(301, duplex)
            for part in (x[:0], x[50:], x[:-50], x[:137], x[-137:]):
                self.assertIsNone(detect(part))

    def test_unique(self):
        # Cada par PCI y mitad debe producir una SSS distinta.
        self.assertEqual(len({tuple(sss(p, h)) for p in range(504) for h in range(2)}), 1008)


if __name__ == '__main__':
    unittest.main()
