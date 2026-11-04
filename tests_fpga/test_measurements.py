"""Synthetic CSV fixtures test the analyzer, not actual FPGA performance."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from scripts.analyze_fpga_latency import main


class MeasurementTests(unittest.TestCase):
    def run_fixture(self,edit=None):
        lines=['config,decision,total_cycles,transfer_cycles,mac_cycles,readback_cycles,other_cycles,clock_hz,match,source']
        for mode in ['C0','C1']:
            for i in range(50,250):
                total=2000 if mode=='C0' else 1000
                lines.append(f'{mode},{i},{total},100,200,100,{total-400},100000000,1,board')
            lines.append(f'PASS,{mode},250 bit-exact replay decisions')
        if edit:lines=edit(lines)
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'fixture.csv';out=Path(tmp)/'result.json';source.write_text('\n'.join(lines))
            with patch.object(sys,'argv',['analyze',str(source),'--output',str(out)]),contextlib.redirect_stdout(io.StringIO()):main()
            return json.loads(out.read_text())

    def test_valid_fixture_statistics(self):
        result=self.run_fixture()
        self.assertEqual(result['median_end_to_end_speedup'],2)
        self.assertEqual(result['configurations']['C1']['total_ms']['p95'],.01)

    def test_rejects_simulation_mismatch_incomplete_and_error(self):
        edits=[lambda rows:[r.replace(',board',',rtl_simulation') for r in rows],
               lambda rows:[r.replace(',1,board',',0,board') for r in rows],
               lambda rows:rows[:-1],lambda rows:rows+['ERROR,timeout'],lambda rows:rows[:2]+rows[3:]]
        for edit in edits:
            with self.assertRaises(ValueError):self.run_fixture(edit)
