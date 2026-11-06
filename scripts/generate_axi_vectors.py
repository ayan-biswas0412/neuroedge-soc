"""Python exact-integer golden vectors shared by direct RTL and host software."""
from pathlib import Path
import random
import json


def main():
    rng=random.Random(695011);out=Path('build/fpga-c1');out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for taps in [1,9,128,144,162,288]:
        for lanes in [1,5,16]:
            for full in [False,True]:
                x=[rng.randint(-32768,32767) if not full else (-32768 if t%2 else 32767) for t in range(taps)]
                w=[[rng.randint(-32768,32767) if not full else (-32768 if (t+l)%2 else 32767) for t in range(taps)] for l in range(lanes)]
                expected=[sum(a*b for a,b in zip(x,row)) for row in w]
                rows.append(' '.join(map(str,[taps,lanes]+x+[v for row in w for v in row]+expected)))
    for case in json.loads(Path('verification/fpga-c1/real_commands.json').read_text()):
        x,w=case['input'],case['weights']
        expected=[sum(a*b for a,b in zip(x,row)) for row in w]
        assert expected==case['expected']
        rows.append(' '.join(map(str,[len(x),len(w)]+x+[v for row in w for v in row]+expected)))
    (out/'vectors.txt').write_text('\n'.join(rows)+'\n');print('Generated',len(rows),'golden commands')

if __name__=='__main__':main()
