"""Unsigned station counters with one common exponent per hour."""
import numpy as np


def pack(values, bits):
    if bits == 8:
        return values.astype('uint8').tobytes()
    # Adjacent 12-bit unsigned codes, followed by 4 padding bits if necessary.
    a = values.astype('uint16', copy=False)
    return np.packbits(((a[:, None] >> np.arange(11, -1, -1)) & 1).astype('uint8')).tobytes()


def unpack(blob, bits, n):
    a = np.frombuffer(blob, dtype='uint8')
    if bits == 8:
        return a.astype('int64')
    return np.unpackbits(a)[:12*n].reshape(n, 12).dot(1 << np.arange(11, -1, -1))


class Ledger:
    """One unsigned code per station + one common shift byte. Restart every hour."""
    def __init__(self, n, bits, rng):
        self.bits, self.n, self.rng = bits, n, rng
        self.state = bytes(1 + (n * bits + 7) // 8)

    def read(self):
        return unpack(self.state[1:], self.bits, self.n) << self.state[0]

    def add(self, dropped):
        x = self.read() + dropped
        shift = max(self.state[0], int(x.max()).bit_length() - self.bits)
        # Unbiased stochastic rounding for this update, before final clipping.
        if shift:
            x = (x + self.rng.integers(0, 1 << shift, size=self.n)) >> shift
            if x.max() >= 1 << self.bits:
                # A rounded code just outside the range is exactly divisible by 2.
                x = (x + self.rng.integers(0, 2, size=self.n)) >> 1
                shift += 1
        assert x.max() < 1 << self.bits
        self.state = bytes([shift]) + pack(x, self.bits)
