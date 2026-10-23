"""INT8 CHW/OIHW convolution with explicit per-output-channel post-ops."""
import math
from .tensors import validate_tensor
from .fixedpoint import _integer, requantize
from .reference import conv2d_accum


def conv2d(x, weights, bias, multipliers, shifts, padding=1, stride=1, relu=True,
           return_accumulators=False):
    ci,h,w = validate_tensor(x,3)
    co,wi,kh,kw = validate_tensor(weights,4)
    validate_tensor(bias,1,32)
    if wi!=ci or len(bias)!=co or len(multipliers)!=co or len(shifts)!=co:
        raise ValueError('channel or parameter length mismatch')
    padding,stride = _integer(padding,'padding'),_integer(stride,'stride')
    if padding<0 or stride<1:
        raise ValueError('invalid padding/stride')
    for m,s in zip(multipliers,shifts):
        requantize(0,m,s,relu)  # Validate the complete post-op contract before work.
    acc = conv2d_accum(x,weights,bias,padding,stride)
    output = [[[requantize(v,multipliers[c],shifts[c],relu) for v in row]
               for row in plane] for c,plane in enumerate(acc)]
    return (output,acc) if return_accumulators else output


def quantized_multiplier(real_multiplier):
    """Offline positive scale ratio -> 31-bit mantissa and signed shift."""
    if not math.isfinite(real_multiplier) or real_multiplier<0:
        raise ValueError('finite nonnegative multiplier required')
    if real_multiplier==0:
        return 0,0
    mantissa,exponent=math.frexp(real_multiplier)
    multiplier=round(mantissa*2**31)
    if multiplier==2**31:
        multiplier//=2; exponent+=1
    shift=31-exponent
    if not -63<=shift<=63:
        raise ValueError('scale ratio not representable')
    return multiplier,shift


def quantize_parameters(weights, bias, input_scale, output_scale):
    """Offline per-output-channel symmetric weights; zero-point zero throughout."""
    import numpy as np
    w=np.asarray(weights,dtype=np.float64)
    b=np.asarray(bias,dtype=np.float64)
    if w.ndim!=4 or min(w.shape)<1 or b.shape!=(w.shape[0],):
        raise ValueError('OIHW weights and O bias required')
    if not np.all(np.isfinite(w)) or not np.all(np.isfinite(b)):
        raise ValueError('nonfinite parameters')
    if not math.isfinite(input_scale) or not math.isfinite(output_scale) or min(input_scale,output_scale)<=0:
        raise ValueError('positive finite activation scales required')
    scales=np.max(np.abs(w),axis=(1,2,3))/127
    scales=np.where(scales==0,1.0,scales)
    qw=np.clip(np.rint(w/scales[:,None,None,None]),-127,127).astype(np.int64)
    qb=np.rint(b/(input_scale*scales))
    if np.any(qb < -2**31) or np.any(qb>=2**31):
        raise OverflowError('quantized bias outside INT32')
    ratios=[quantized_multiplier(input_scale*s/output_scale) for s in scales]
    return {'weights':qw.tolist(),'bias':qb.astype(np.int64).tolist(),
            'weight_scales':scales.tolist(),'input_scale':input_scale,'output_scale':output_scale,
            'multipliers':[m for m,s in ratios],'shifts':[s for m,s in ratios]}
