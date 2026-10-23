"""Strict rectangular integer tensor validation shared by golden operators."""
from .fixedpoint import _integer


def validate_tensor(tensor, rank, bits=8):
    if rank == 0:
        value = _integer(tensor,'tensor element')
        if not -(1 << (bits-1)) <= value < (1 << (bits-1)):
            raise ValueError('tensor element outside INT'+str(bits))
        return ()
    if not hasattr(tensor,'__len__') or len(tensor)==0:
        raise ValueError('nonempty tensor required')
    shapes = [validate_tensor(row,rank-1,bits) for row in tensor]
    if any(s!=shapes[0] for s in shapes):
        raise ValueError('ragged tensor')
    return (len(tensor),)+shapes[0]
