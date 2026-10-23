"""Power/log2 features and explicitly training-only calibration."""
import math
from .fixedpoint import _integer, requantize
from .reference import LOG2_Q8


def power_log2_q8(real, imag):
    real, imag = _integer(real, 'real'), _integer(imag, 'imag')
    if abs(real) > 2**22 or abs(imag) > 2**22:
        raise ValueError('DFT component exceeds supported bound')
    return log2_u64_q8(real*real+imag*imag)


def log2_u64_q8(power):
    power = _integer(power, 'power')
    if not 0 <= power < 2**64:
        raise ValueError('power must fit UINT64')
    power = max(1,power)
    exponent = power.bit_length()-1
    index = ((power-(1<<exponent))*16)>>exponent
    return 256*exponent+LOG2_Q8[index]


def log_context(context):
    real, imag = context['real'], context['imag']
    if not real or len(real)!=len(imag):
        raise ValueError('channel shape mismatch')
    for r,i in zip(real,imag):
        if len(r)!=24 or len(i)!=24 or any(len(row)!=32 for row in r+i):
            raise ValueError('expected channel x 24 x 32')
    return [[[power_log2_q8(r,i) for r,i in zip(rr,ii)]
             for rr,ii in zip(rc,ic)] for rc,ic in zip(real,imag)]


def fit_variance(records):
    """Population variance of FILTERED training samples; exact integer sums."""
    totals = squares = counts = None
    ids = []
    for record in records:
        if record['split']!='train' or not record['record_id'] or record['record_id'] in ids:
            raise ValueError('unique training record identifiers required')
        data = record['samples']
        if not data or not data[0] or len({len(row) for row in data})!=1:
            raise ValueError('nonempty rectangular channels required')
        if totals is None:
            totals, squares, counts = [0]*len(data),[0]*len(data),[0]*len(data)
        if len(data)!=len(totals):
            raise ValueError('channel count changed')
        for c,row in enumerate(data):
            values = [_integer(v,'sample') for v in row]
            if any(not -32768<=v<=32767 for v in values):
                raise ValueError('expected filtered INT16 samples')
            totals[c]+=sum(values); squares[c]+=sum(v*v for v in values); counts[c]+=len(values)
        ids.append(record['record_id'])
    if not ids or min(counts)<2:
        raise ValueError('at least two samples per channel required')
    variances = [max(1.0,(ss*n-s*s)/(n*n)) for s,ss,n in zip(totals,squares,counts)]
    return {'schema':'neuroedge.calibration.v1','training_records':ids,
            'sample_counts':counts,'variance_counts_squared':variances,
            'offsets_q8':[round(256*math.log2(v)) for v in variances]}


def fit_feature_scale(contexts, variance):
    """One symmetric tensor scale, fitted only to contexts from declared training records."""
    maximum = 0
    count = 0
    offsets = variance['offsets_q8']
    for context in contexts:
        if context['split']!='train' or context['record_id'] not in variance['training_records']:
            raise ValueError('feature calibration must use declared training records')
        logs = log_context(context)
        if len(logs)!=len(offsets):
            raise ValueError('channel count mismatch')
        maximum = max(maximum,max(abs(v-offsets[c]) for c,plane in enumerate(logs) for row in plane for v in row))
        count+=1
    if not count:
        raise ValueError('no training contexts')
    # Q8 input units per output count. At least one Q8 unit avoids unbounded gain.
    q8_units_per_count = max(1.0,maximum/127)
    return dict(variance, feature_contexts=count, zero_point=0,
                feature_scale_log2=q8_units_per_count/256,
                multiplier=round(2**24/q8_units_per_count), shift=24)


def quantize_context(context, calibration):
    logs = log_context(context)
    offsets = calibration['offsets_q8']
    if len(logs)!=len(offsets) or calibration.get('zero_point')!=0:
        raise ValueError('incompatible calibration')
    return [[[requantize(v-offsets[c],calibration['multiplier'],calibration['shift'])
              for v in row] for row in plane] for c,plane in enumerate(logs)]
