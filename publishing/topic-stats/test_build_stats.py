# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import build_stats as b
import os
import subprocess
import sys

_BUILD = None


def setUpModule():
    """build_stats.py is hash-pinned, so its default --source (../hf-exam) is kept; when that
    holds no build (kapa_exam does not track output-1st/2nd), build one from this commit."""
    global _BUILD
    if (b.SOURCE / 'output-1st').is_dir() and (b.SOURCE / 'output-2nd').is_dir():
        return
    # The 2nd-exam statistics cover rounds 19-37, whose 19-24 labels are private inputs.
    private = os.environ.get('KAPA_EXAM_PRIVATE_LABELS')
    if not private:
        raise unittest.SkipTest('needs the private 2nd-exam round 19-24 label inputs: set KAPA_EXAM_PRIVATE_LABELS')
    _BUILD = tempfile.TemporaryDirectory()
    out = Path(_BUILD.name)
    subprocess.run([sys.executable, '-I', '-B', str(b.SOURCE / 'build_exam.py'), '--release', 'v2', '--private-labels', private,
                    '--out-1st', str(out / 'output-1st'), '--out-2nd', str(out / 'output-2nd')],
                   check=True, capture_output=True)
    b.SOURCE = out


def tearDownModule():
    if _BUILD is not None:
        _BUILD.cleanup()

class StatsTests(unittest.TestCase):
    def test_slope_and_standard_error(self):
        slope,se=b.slope_se([1,2,3,4],[1,2,3,4])
        self.assertAlmostEqual(slope,1); self.assertAlmostEqual(se,0)
        slope,se=b.slope_se([1,2,3],[1,2,2])
        self.assertAlmostEqual(slope,.5); self.assertAlmostEqual(se, 1/(12**.5))
        with self.assertRaises(ValueError): b.slope_se([1,2],[1,2])

    def test_real_data_and_zero_filling(self):
        rows,tax,_=b.load(b.SOURCE,1)
        rr,areas,area,leaf=b.subject_data(rows,tax,'real_estate')
        self.assertEqual(rr,list(range(27,38)))
        self.assertTrue(any((a,r) not in area for a in areas for r in rr))
        self.assertTrue(all(sum(area.get((a,r),{}).get('count',0) for a in areas)==40 for r in rr))
        rows,tax,_=b.load(b.SOURCE,2)
        for subject in b.EXPECTED[2]:
            self.assertEqual(b.subject_data(rows,tax,subject)[0],list(range(19,38)))

    def test_invalid_missing_round_and_corrupt_total(self):
        rows,tax,_=b.load(b.SOURCE,1)
        with self.assertRaises(ValueError): b.subject_data([r for r in rows if not(r['subject']=='economics' and r['round']==19)],tax,'economics')
        rows=[dict(r) for r in rows]
        next(r for r in rows if r['subject']=='economics' and r['leaf'] is None)['count']+=1
        with self.assertRaises(ValueError): b.subject_data(rows,tax,'economics')

    def test_repeat_and_accessibility_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            x=Path(tmp)/'a'; y=Path(tmp)/'b'; b.build(b.SOURCE,x); b.build(b.SOURCE,y)
            one={p.name:hashlib.sha256(p.read_bytes()).digest() for p in x.iterdir()}
            two={p.name:hashlib.sha256(p.read_bytes()).digest() for p in y.iterdir()}
            self.assertEqual(one,two); self.assertEqual(len(one),17)
            for p in x.glob('*.svg'):
                root=ET.parse(p).getroot(); ns='{http://www.w3.org/2000/svg}'
                self.assertEqual(root.attrib['role'],'img'); self.assertIsNotNone(root.find(ns+'title')); self.assertIsNotNone(root.find(ns+'desc'))
            ns='{http://www.w3.org/2000/svg}'
            cells = 0
            for p in x.glob('*-heatmap.svg'):
                children=list(ET.parse(p).getroot().find(ns+'g'))
                for idx, rect in enumerate(children):
                    if rect.tag != ns+'rect': continue
                    value=children[idx+1]
                    self.assertEqual(value.tag,ns+'text')
                    alpha=float(rect.attrib['fill-opacity'])
                    rgb=[(alpha*c+(1-alpha)*255)/255 for c in (0,114,178)]
                    lin=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
                    lum=sum(a*v for a,v in zip((.2126,.7152,.0722),lin))
                    ratio=(lum+.05)/.05 if value.attrib['fill']=='#000000' else 1.05/(lum+.05)
                    self.assertGreaterEqual(ratio,4.5, (p.name,rect.attrib,value.text))
                    cells+=1
            self.assertGreater(cells,1000)
            for p in x.glob('*-areas.svg'):
                children=list(ET.parse(p).getroot().find(ns+'g'))
                for idx, line in enumerate(children):
                    if line.tag != ns+'line': continue
                    label=children[idx-1]
                    self.assertEqual(label.tag,ns+'text')
                    # Allow 16px per glyph for conservative 12px-font label width.
                    self.assertGreaterEqual(float(line.attrib['x1']) - (float(label.attrib['x']) + 16*len(label.text)), 45, (p.name,label.text))
            report=(x/'REPORT.md').read_text(encoding='utf-8')
            self.assertIn('AGPL-3.0-only',report); self.assertIn('does not predict',report)

if __name__=='__main__': unittest.main()
