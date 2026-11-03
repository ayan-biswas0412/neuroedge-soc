"""Final Q8 logits and deterministic k-of-n alarm state."""
from collections import deque
from .fixedpoint import _integer,round_shift,saturate,requantize
from .se import dense_accum


def classify(vector, params):
    accum=dense_accum(vector,params['weights'],params['bias'])
    if len(accum)!=2 or len(params['multipliers'])!=2 or len(params['shifts'])!=2:
        raise ValueError('binary classifier needs two outputs')
    logits=[]
    for a,m,s in zip(accum,params['multipliers'],params['shifts']):
        requantize(0,m,s)
        logits.append(saturate(round_shift(a*m,s),32))
    # Class zero wins an exact tie. Margin is wide signed subtraction.
    return {'accumulators':accum,'logits_q8':logits,'class':int(logits[1]>logits[0]),
            'margin_q8':logits[1]-logits[0]}


class Alarm:
    """Threshold ties are positive; require n observations after reset before alarm."""
    def __init__(self,k=3,n=5,threshold_q8=0):
        self.k,self.n=_integer(k,'k'),_integer(n,'n')
        self.threshold=_integer(threshold_q8,'threshold')
        if not 1<=self.k<=self.n:
            raise ValueError('require 1 <= k <= n')
        self.reset()

    def reset(self):
        self.history=deque(maxlen=self.n)
        self.active=False
        self.last_sample=None

    def push(self,margin_q8,end_sample):
        margin_q8,end_sample=_integer(margin_q8,'margin'),_integer(end_sample,'end_sample')
        if end_sample<0 or (self.last_sample is not None and end_sample<=self.last_sample):
            raise ValueError('decision timestamps must strictly increase')
        self.history.append(margin_q8>=self.threshold)
        ready=len(self.history)==self.n
        active=ready and sum(self.history)>=self.k
        result={'end_sample':end_sample,'positive':bool(self.history[-1]),'ready':ready,
                'active':active,'onset':active and not self.active}
        self.active=active
        self.last_sample=end_sample
        return result
