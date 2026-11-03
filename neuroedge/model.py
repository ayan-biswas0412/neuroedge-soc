"""Complete three-stage integer model composition; weights supplied explicitly."""
from .convolution import conv2d
from .se import excitation
from .pooling import pool2d,global_average
from .classifier import classify
from .tensors import validate_tensor


def infer(features, model, return_trace=False):
    if validate_tensor(features,3)!=(18,24,32) or len(model['stages'])!=3:
        raise ValueError('expected 18x24x32 features and three stages')
    x=features
    trace=[]
    for index,stage in enumerate(model['stages']):
        conv=stage['conv']
        expected=[16,32,32][index]
        x=conv2d(x,conv['weights'],conv['bias'],conv['multipliers'],conv['shifts'],padding=1)
        if len(x)!=expected:
            raise ValueError('incorrect stage output channels')
        se=excitation(x,stage['se'],return_trace=True)
        x=pool2d(se['output']) if index<2 else se['output']
        if return_trace:
            trace.append({'se':se,'output':x})
    vector=global_average(x)
    result=classify(vector,model['fc'])
    result['embedding']=vector
    if return_trace:
        result['stages']=trace
    return result


def parameter_count(model):
    def count(x):
        return sum(count(v) for v in x) if isinstance(x,list) else 1
    total=0
    for stage in model['stages']:
        for layer in [stage['conv'],stage['se']['fc1'],stage['se']['fc2']]:
            total+=count(layer['weights'])+count(layer['bias'])
    return total+count(model['fc']['weights'])+count(model['fc']['bias'])
