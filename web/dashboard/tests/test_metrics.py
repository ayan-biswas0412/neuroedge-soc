import unittest
from metrics import summarize
class Metrics(unittest.TestCase):
    def fixture(self):
        lines=[]
        for k,m in enumerate(('C0','C1','C2','C3')):
            for i in range(28):
                n=1000-k*100+i; lines.extend([f'{m},{i},{n},10,20,30,{n-60},100000000,1,board',f'EEG,{m},{i},score_ppm=1000,alarm=0'])
            lines.append(f'PASS,{m},28 replay decisions')
        return '\n'.join(lines)
    def test_complete(self):
        d=summarize(self.fixture(),{'seizure_intervals_seconds':[]});self.assertTrue(d['valid']);self.assertEqual(d['modes']['C0']['timed'],27);self.assertEqual(d['modes']['C3']['confusion']['tn'],28);self.assertGreater(d['modes']['C3']['speedup']['median'],1)
    def test_failed(self):
        d=summarize(self.fixture().replace('PASS,C3,28 replay decisions','ERROR,C3'),{});self.assertFalse(d['valid']);self.assertNotIn('speedup',d['modes']['C3'])
    def test_no_labels(self): self.assertIsNone(summarize(self.fixture(),{'labels_available':False})['modes']['C0']['confusion'])
    def test_source(self): self.assertFalse(summarize(self.fixture().replace(',board',',simulated'),{})['valid'])
    def test_duplicate(self): self.assertFalse(summarize(self.fixture()+'\nC0,0,1000,10,20,30,940,100000000,1,board',{})['valid'])
if __name__=='__main__':unittest.main()
