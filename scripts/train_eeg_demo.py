"""Train/validate once, then evaluate held-out recording; preserve all provenance."""
import argparse
import copy
import json
import random
from pathlib import Path
import numpy as np
import torch
from sklearn.metrics import average_precision_score
from neuroedge.eeg_demo import ROOT,SPLITS,MONTAGE,annotations,read_eeg,frontend,contexts,labels_at,metrics,smooth,sha256
from neuroedge.eeg_network import NeuroEdge


def probabilities(model,x):
    model.eval()
    with torch.no_grad():
        return np.concatenate([model(torch.from_numpy(x[i:i+64])).softmax(1)[:,1].numpy() for i in range(0,len(x),64)])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--epochs',type=int,default=30);args=parser.parse_args()
    seed=695009
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    data=ROOT/'data/chbmit/chb01';out=ROOT/'artifacts/eeg_demo';out.mkdir(parents=True,exist_ok=True)
    cache=ROOT/'build/eeg_demo';cache.mkdir(parents=True,exist_ok=True)
    events=annotations((data/'chb01-summary.txt').read_text())
    sums=np.zeros(18);squares=np.zeros(18);n=0;provenance={}
    for split,records in SPLITS.items():
        if split=='test':continue  # Test remains untouched until model and threshold are frozen.
        for record in records:
            path=data/(record+'.edf');raw=read_eeg(path);front=frontend(raw)
            np.savez(cache/(record+'.npz'),log2=front['log2'])
            if split=='train':
                f=front['filtered'][:,2560:]  # Exclude 10-second startup only from statistics.
                sums+=f.sum(1);squares+=(f*f).sum(1);n+=f.shape[1]
            provenance[record]={'split':split,'sha256':sha256(path),'events_seconds':events[record]}
            print('Prepared',record,raw.shape,flush=True)
    variance=np.maximum(1,squares/n-(sums/n)**2);offsets=np.log2(variance)
    maximum=max(float(np.max(abs(np.load(cache/(r+'.npz'))['log2']-offsets[:,None,None]))) for r in SPLITS['train'])
    scale=max(1/256,maximum/127)
    sets={}
    for split in ['train','validation']:
        xx=[];yy=[];ee=[]
        for r in SPLITS[split]:
            x,q,ends=contexts(np.load(cache/(r+'.npz'))['log2'],offsets,scale)
            y=labels_at(ends,events[r]);valid=ends>=2560
            # Training only: retain all positives and every fifth negative decision.
            if split=='train':valid &= (y==1)|(np.arange(len(y))%5==0)
            xx.append(x[valid]);yy.append(y[valid]);ee.append(ends[valid])
        sets[split]=(np.concatenate(xx),np.concatenate(yy),np.concatenate(ee))
    train_x,train_y,_=sets['train'];val_x,val_y,val_ends=sets['validation']
    model=NeuroEdge();assert sum(p.numel() for p in model.parameters())==17814
    optimizer=torch.optim.Adam(model.parameters(),lr=.001,weight_decay=1e-4)
    weights=np.where(train_y==1,1/max(1,sum(train_y)),1/max(1,sum(train_y==0)))
    sampler=torch.utils.data.WeightedRandomSampler(torch.from_numpy(weights),num_samples=2048,replacement=True)
    loader=torch.utils.data.DataLoader(torch.utils.data.TensorDataset(torch.from_numpy(train_x),torch.from_numpy(train_y)),batch_size=32,sampler=sampler)
    best=-1;history=[];best_state=None
    for epoch in range(args.epochs):
        model.train();losses=[]
        for x,y in loader:
            optimizer.zero_grad();loss=torch.nn.functional.cross_entropy(model(x),y);loss.backward();optimizer.step();losses.append(float(loss.detach()))
        prob=probabilities(model,val_x);ap=float(average_precision_score(val_y,prob))
        history.append({'epoch':epoch+1,'training_loss':float(np.mean(losses)),'validation_average_precision':ap})
        if ap>best:best=ap;best_state=copy.deepcopy(model.state_dict());best_epoch=epoch+1
        print(history[-1],flush=True)
    model.load_state_dict(best_state)
    val_prob=probabilities(model,val_x)
    # Threshold selected on validation only: maximize smoothed F1, prefer higher threshold on ties.
    from sklearn.metrics import f1_score
    grid=np.unique(np.r_[np.linspace(.01,.99,99),np.quantile(val_prob,np.linspace(0,1,201))])
    threshold=max(grid,key=lambda t:(f1_score(val_y,smooth(val_prob,t),zero_division=0),t))
    torch.save(model.state_dict(),out/'weights.pt')
    calibration={'training_records':SPLITS['train'],'offsets_log2':offsets.tolist(),'variance_counts_squared':variance.tolist(),
                 'feature_scale_log2':scale,'cnn_conditioning_divisor':8,'threshold':float(threshold),'alarm_k':3,'alarm_n':5}
    (out/'calibration.json').write_text(json.dumps(calibration,indent=2)+'\n')
    # Only now open the held-out EDF. Do not select epochs/threshold from it.
    record=SPLITS['test'][0];path=data/(record+'.edf');raw=read_eeg(path);front=frontend(raw)
    test_x,test_q,ends=contexts(front['log2'],offsets,scale);valid=ends>=2560
    test_x,test_q,ends=test_x[valid],test_q[valid],ends[valid]
    y=labels_at(ends,events[record]);prob=probabilities(model,test_x)
    provenance[record]={'split':'test','sha256':sha256(path),'events_seconds':events[record]}
    result={'scope':'single-patient four-record research demonstration; floating-point CNN with quantized/dequantized input',
            'seed':seed,'torch':torch.__version__,'splits':SPLITS,'montage':MONTAGE,'records':provenance,
            'summary_sha256':sha256(data/'chb01-summary.txt'),'parameter_count':17814,'best_epoch':best_epoch,
            'training_windows':len(train_y),'training_positive_windows':int(sum(train_y)),'history':history,
            'validation':metrics(val_y,val_prob,val_ends,events[SPLITS['validation'][0]],threshold),
            'test':metrics(y,prob,ends,events[record],threshold),'weights_sha256':sha256(out/'weights.pt')}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    np.savez_compressed(out/'test_predictions.npz',ends=ends,labels=y,probabilities=prob,alarms=smooth(prob,threshold))
    # Pick a trace by annotation midpoint, never by favorable model output.
    midpoint=sum(events[record][0])/2;index=int(np.argmin(abs(ends/256-midpoint)))
    model.eval()
    with torch.no_grad():_,trace=model(torch.from_numpy(test_x[index:index+1]),True)
    start=int(ends[index]-1120);frame_start=start//32
    segment_start=max(0,int((events[record][0][0]-30)*256));segment_end=min(raw.shape[1],int((events[record][0][1]+30)*256))
    np.savez_compressed(out/'signal_trace.npz',raw_uv=raw[:,segment_start:segment_end],
       counts=front['counts'][:,segment_start:segment_end],band=front['band'][:,segment_start:segment_end],
       filtered=front['filtered'][:,segment_start:segment_end],sample_times=np.arange(segment_start,segment_end)/256,
       context_counts=front['counts'][:,start:start+1120],context_filtered=front['filtered'][:,start:start+1120],
       real=front['real'][:,:,frame_start:frame_start+32],imag=front['imag'][:,:,frame_start:frame_start+32],
       power=front['power'][:,:,frame_start:frame_start+32],log2=front['log2'][:,:,frame_start:frame_start+32],
       features_int8=test_q[index],features_float=test_x[index],context_end=ends[index],
       **{k:v.detach().numpy()[0] for k,v in trace.items()})
    print(json.dumps({'validation':result['validation'],'test':result['test']},indent=2),flush=True)

if __name__=='__main__':main()
