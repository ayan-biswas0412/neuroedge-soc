"""Squeeze/excitation: pre-pool squeeze, INT8 FC1, Q8 FC2, Q15 gates."""
import math
from .tensors import validate_tensor
from .fixedpoint import _integer, requantize, round_shift, saturate
from .pooling import global_average

SIGMOID_Q15 = tuple(round(32768/(1+math.exp(-i/16))) for i in range(-128,129))


def dense_accum(x, weights, bias):
    validate_tensor(x,1)
    co,ci=validate_tensor(weights,2)
    validate_tensor(bias,1,32)
    if len(x)!=ci or len(bias)!=co:
        raise ValueError('dense dimensions disagree')
    result=[b+sum(a*w for a,w in zip(x,row)) for row,b in zip(weights,bias)]
    if any(not -2**31<=v<2**31 for v in result):
        raise OverflowError('dense INT32 overflow')
    return result


def sigmoid_q15(x_q8):
    x_q8=_integer(x_q8,'sigmoid input')
    # Nearest LUT sample, ties away; clamp the input to [-8,+8].
    index=max(-128,min(128,round_shift(x_q8,4)))
    return SIGMOID_Q15[index+128]


def scale_channels(x, gates):
    channels,_,_=validate_tensor(x,3)
    gates=[_integer(g,'gate') for g in gates]
    if len(gates)!=channels or any(not 0<=g<=32768 for g in gates):
        raise ValueError('one unsigned Q15 gate in [0,1] per channel required')
    return [[[saturate(round_shift(v*gates[c],15),8) for v in row]
              for row in plane] for c,plane in enumerate(x)]


def excitation(x, params, return_trace=False):
    """fc1 params use INT8 output; fc2 multiplier/shift outputs signed Q8."""
    squeeze=global_average(x)
    f1,f2=params['fc1'],params['fc2']
    a1=dense_accum(squeeze,f1['weights'],f1['bias'])
    if len(f1['multipliers'])!=len(a1) or len(f1['shifts'])!=len(a1):
        raise ValueError('fc1 post-op dimensions disagree')
    hidden=[requantize(a,m,s,True) for a,m,s in zip(a1,f1['multipliers'],f1['shifts'])]
    a2=dense_accum(hidden,f2['weights'],f2['bias'])
    if len(a2)!=len(squeeze) or len(f2['multipliers'])!=len(a2) or len(f2['shifts'])!=len(a2):
        raise ValueError('fc2 output/post-op dimensions disagree')
    logits=[]
    for a,m,s in zip(a2,f2['multipliers'],f2['shifts']):
        requantize(0,m,s)  # Same multiplier/shift validity, wider output here.
        logits.append(saturate(round_shift(a*m,s),16))
    gates=[sigmoid_q15(v) for v in logits]
    output=scale_channels(x,gates)
    trace={'squeeze':squeeze,'fc1_accum':a1,'hidden':hidden,'fc2_accum':a2,
           'logits_q8':logits,'gates_q15':gates,'output':output}
    return trace if return_trace else output
