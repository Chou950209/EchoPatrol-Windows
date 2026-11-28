import io
import unittest
import numpy as np
from audio_core import SR, WINDOW, windows, add_noise, sha256, preemphasis, audio_stats
from analysis_engine import analyze
from reports import as_html, as_json, as_pdf

class FakeSession:
    def run(self, outputs, feed):
        assert feed['wav'].shape == (1, 64600)
        return [np.array([[0.8, 0.2]], dtype=np.float32)]

class Tests(unittest.TestCase):
    def test_preemphasis(self):
        r=preemphasis(np.array([1.,2.,3.],dtype='float32'))
        np.testing.assert_allclose(r,[1,1.03,1.06],atol=1e-6)
    def test_short_repeat(self):
        cases=list(windows(np.ones(2000,dtype='float32')))
        self.assertEqual(cases[0][1].shape,(1,WINDOW))
    def test_long_segments(self):
        cases=list(windows(np.ones(SR*20,dtype='float32'),max_windows=4))
        self.assertEqual(len(cases),4)
    def test_noise(self):
        self.assertEqual(len(add_noise(np.ones(1000),20)),1000)
    def test_hash(self):
        self.assertEqual(sha256(b''),'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
    def test_analysis(self):
        a=analyze(FakeSession(),np.ones(SR*5,dtype='float32'))
        self.assertTrue(a['segments'])
        self.assertIn('mean_spoof_score',a['summary'])
    def test_silence_rejected(self):
        with self.assertRaises(ValueError): analyze(FakeSession(),np.zeros(SR,dtype='float32'))
    def test_reports(self):
        a=analyze(FakeSession(),np.ones(SR*2,dtype='float32'))
        doc={'filename':'研究音訊.wav','sha256':sha256(b'abc'),'analysis':a}
        self.assertIn(b'EchoPatrol',as_html(doc))
        self.assertIn(b'analysis',as_json(doc))
        self.assertTrue(as_pdf(doc).startswith(b'%PDF'))
    def test_escape_html(self):
        doc={'filename':'<script>hello</script>','analysis':{'summary':{},'segments':[]}}
        self.assertNotIn('<script>',as_html(doc).decode())

if __name__=='__main__':unittest.main()
