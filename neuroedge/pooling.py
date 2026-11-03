"""INT8 pooling with floor windows and nearest-away average rounding."""
from .tensors import validate_tensor
from .fixedpoint import _integer
from .filtering import round_ratio


def pool2d(x, kernel=2, stride=2, mode='max'):
    _,h,w=validate_tensor(x,3)
    kernel,stride=_integer(kernel,'kernel'),_integer(stride,'stride')
    if kernel<1 or stride<1 or kernel>min(h,w) or mode not in ('max','average'):
        raise ValueError('invalid pooling configuration')
    result=[]
    for plane in x:
        output=[]
        for r in range(0,h-kernel+1,stride):
            row=[]
            for c in range(0,w-kernel+1,stride):
                values=[plane[i][j] for i in range(r,r+kernel) for j in range(c,c+kernel)]
                row.append(max(values) if mode=='max' else round_ratio(sum(values),len(values)))
            output.append(row)
        result.append(output)
    return result


def global_average(x):
    _,h,w=validate_tensor(x,3)
    return [round_ratio(sum(sum(row) for row in plane),h*w) for plane in x]


def channel_sums(x):
    """Exact sums/count for streaming squeeze; do not average partial tile means."""
    _,h,w=validate_tensor(x,3)
    sums=[sum(sum(row) for row in plane) for plane in x]
    if any(not -2**31<=value<2**31 for value in sums):
        raise OverflowError('pool INT32 sum overflow')
    return sums,h*w
