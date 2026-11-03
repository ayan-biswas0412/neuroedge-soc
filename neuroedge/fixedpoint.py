"""Version 0.1 integer arithmetic contract shared by future blocks and RTL."""
import operator


def _integer(value, name):
    if isinstance(value, bool):
        raise TypeError(name + ' must be an integer, not bool')
    try:
        return operator.index(value)
    except TypeError:
        raise TypeError(name + ' must be an integer') from None


def saturate(value, bits):
    """Clamp an integer to a signed two's-complement range of 1..64 bits."""
    value, bits = _integer(value, 'value'), _integer(bits, 'bits')
    if not 1 <= bits <= 64:
        raise ValueError('bits must be in [1, 64]')
    return max(-(1 << (bits - 1)), min((1 << (bits - 1)) - 1, value))


def round_shift(value, shift):
    """Nearest, ties away from zero. Negative shift is an exact left shift.

    Python intermediate precision is unbounded. shift must be in [-63, 63].
    No saturation occurs here; the caller applies the destination-width clamp.
    """
    value, shift = _integer(value, 'value'), _integer(shift, 'shift')
    if not -63 <= shift <= 63:
        raise ValueError('shift must be in [-63, 63]')
    if shift <= 0:
        return value << -shift
    magnitude = (abs(value) + (1 << (shift - 1))) >> shift
    return -magnitude if value < 0 else magnitude


def requantize(value, multiplier, shift, relu=False):
    """INT32 accumulator * unsigned 31-bit multiplier, round, INT8 clamp, ReLU.

    Symmetric quantization, zero point 0. Bias must already be included in value.
    The multiplication and optional left shift use exact integer intermediates.
    """
    value = _integer(value, 'value')
    multiplier = _integer(multiplier, 'multiplier')
    shift = _integer(shift, 'shift')
    if not -(1 << 31) <= value < (1 << 31):
        raise ValueError('value must fit signed INT32')
    if not 0 <= multiplier < (1 << 31):
        raise ValueError('multiplier must fit unsigned 31 bits')
    if not isinstance(relu, bool):
        raise TypeError('relu must be bool')
    result = saturate(round_shift(value * multiplier, shift), 8)
    return max(0, result) if relu else result
