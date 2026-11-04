"""Trainable 17,814-parameter µSE-CNN; exposes every intermediate tensor."""
import torch
from torch import nn


class SE(nn.Module):
    def __init__(self,channels):
        super().__init__()
        self.fc1=nn.Linear(channels,channels//4)
        self.fc2=nn.Linear(channels//4,channels)

    def forward(self,x,trace=None,prefix=''):
        squeeze=x.mean(dim=(2,3))
        hidden=torch.relu(self.fc1(squeeze))
        excitation=self.fc2(hidden)
        gates=torch.sigmoid(excitation)
        scaled=x*gates[:,:,None,None]
        if trace is not None:
            for name,value in [('squeeze',squeeze),('hidden',hidden),('excitation',excitation),('gates',gates),('scaled',scaled)]:
                trace[prefix+name]=value
        return scaled


class NeuroEdge(nn.Module):
    def __init__(self):
        super().__init__()
        self.convs=nn.ModuleList([nn.Conv2d(18,16,3,padding=1),nn.Conv2d(16,32,3,padding=1),nn.Conv2d(32,32,3,padding=1)])
        self.ses=nn.ModuleList([SE(16),SE(32),SE(32)])
        self.fc=nn.Linear(32,2)

    def forward(self,x,return_trace=False):
        trace={} if return_trace else None
        for i,(conv,se) in enumerate(zip(self.convs,self.ses)):
            prefix=f'stage{i+1}_'
            y=conv(x); x=torch.relu(y)
            if trace is not None: trace[prefix+'conv']=y; trace[prefix+'relu']=x
            x=se(x,trace,prefix)
            if i<2: x=torch.nn.functional.max_pool2d(x,2)
            if trace is not None: trace[prefix+'output']=x
        embedding=x.mean(dim=(2,3))
        logits=self.fc(embedding)
        if trace is not None:
            trace['embedding']=embedding; trace['logits']=logits; trace['probabilities']=logits.softmax(dim=1)
            return logits,trace
        return logits
