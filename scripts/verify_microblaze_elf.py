"""Check the compiled executable's load segments against the C1 memory contract."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def inspect(path):
    data=path.read_bytes()
    if data[:6]!=b'\x7fELF\x01\x01':
        raise ValueError('Require ELF32 little-endian')
    fields=struct.unpack_from('<HHIIIIIHHHHHH',data,16)
    kind,machine,version,entry,phoff,_,_,_,phsize,phnum,*_=fields
    if kind!=2 or machine!=189 or version!=1:
        raise ValueError('Require a linked MicroBlaze executable')
    ranges=[]
    for i in range(phnum):
        ptype,offset,vaddr,paddr,filesz,memsz,flags,align=struct.unpack_from('<IIIIIIII',data,phoff+i*phsize)
        if ptype!=1 or memsz==0:continue
        if filesz>memsz or offset+filesz>len(data):raise ValueError('Invalid load segment')
        end=paddr+memsz
        if not ((0<=paddr<end<=0x8000) or (0x80000000<=paddr<end<=0x81000000)):
            raise ValueError(f'Segment violates BRAM/firmware DDR bounds: {paddr:x}..{end:x}')
        if vaddr!=paddr:raise ValueError('Unexpected virtual address translation')
        ranges.append({'start':hex(paddr),'end_exclusive':hex(end),'bytes_in_memory':memsz,'flags':flags})
    if not ranges or not any(int(r['start'],16)<=entry<int(r['end_exclusive'],16) and r['flags']&1 for r in ranges):
        raise ValueError('Entry point is not in an executable load segment')
    return {'status':'PASS','file':str(path),'sha256':hashlib.sha256(data).hexdigest(),
            'entry':hex(entry),'load_segments':ranges,'physical_execution':'NOT RUN'}


def main():
    p=argparse.ArgumentParser();p.add_argument('elf',type=Path);p.add_argument('--output',type=Path);args=p.parse_args()
    result=inspect(args.elf);text=json.dumps(result,indent=2)+'\n'
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(text)
    print(text)


if __name__=='__main__':main()
