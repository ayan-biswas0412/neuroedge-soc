"""Python exact-integer golden vectors shared by direct RTL and host software."""
from pathlib import Path
import random
import json
import math


def main():
    rng=random.Random(695011);out=Path('build/fpga-c1');out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for taps in [1,2,3,9,127,128,144,162,287,288]:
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
    # Distinct resident groups and extreme/zero/mixed-sign powers.
    groups = [[[rng.randint(-32768,32767) for t in range(128)] for lane in range(16)]
              for group in range(3)]
    groups[0][0] = [0] * 128
    groups[0][1] = [0] * 128
    groups[1][0] = [-32768] * 128
    groups[1][1] = [-32768] * 128
    groups[2][0] = [1] + [0] * 127
    groups[2][1] = [0] * 128
    patterns = [[0]*128, [-32768]*128, [1]+[0]*127,
                [rng.randint(-32768,32767) for t in range(128)]]
    lines = [" ".join(map(str,(v for group in groups for lane in group for v in lane)))]
    for x in patterns:
        results = []
        for group in groups:
            sums = [sum(a*b for a,b in zip(x,lane)) for lane in group]
            for real, imag in zip(sums[::2],sums[1::2]):
                shift = max(0,max(abs(real),abs(imag)).bit_length()-15)
                p = (abs(real)>>shift)**2 + (abs(imag)>>shift)**2
                if not p:
                    results.append("80000000")
                    continue
                m = p.bit_length()-1
                idx = ((p*256)>>m)&255
                code = 4096*(2*shift+m)+round(4096*math.log2(1+idx/256))
                assert abs(code/4096-math.log2(real*real+imag*imag))<0.006
                results.append(f"{code:08x}")
        lines.append(" ".join(map(str,x))+" "+" ".join(results))
    (out/'c3-vectors.txt').write_text("\n".join(lines)+"\n")
    (out/'vectors.txt').write_text('\n'.join(rows)+'\n');print('Generated',len(rows),'golden commands')

if __name__=='__main__':main()
