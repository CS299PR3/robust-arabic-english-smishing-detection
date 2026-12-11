import sys
import unittest
from pathlib import Path
from collections import Counter
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from deterministic_features import choose, vocabulary, fit_model

class DeterministicFeatureTests(unittest.TestCase):
    def test_tie_break_and_indices(self):
        self.assertEqual(choose({'bb': 2, 'aa': 2, 'cc': 3, 'أب': 2}, 2), {'aa': 0, 'cc': 1})
    def test_input_order_does_not_change_selection(self):
        a = Counter({'word': 4, 'another': 1, 'حساب': 1})
        self.assertEqual(choose(a, 2), choose(dict(reversed(list(a.items()))), 2))
    def test_training_analyzer_and_diagnostics(self):
        v, stats = vocabulary(['HELLO world', 'hello حساب'], 3)
        self.assertIn('hello', v)
        self.assertNotIn('HELLO', v)
        self.assertEqual(stats['selected_features'], 3)
        self.assertEqual(stats['ordered_vocabulary_sha256'], vocabulary(['hello حساب', 'HELLO world'], 3)[1]['ordered_vocabulary_sha256'])
    def test_empty_rejected(self):
        with self.assertRaises(ValueError): vocabulary([''])
    def test_held_out_text_does_not_change_vocabulary(self):
        model, stats = fit_model(['normal message', 'fraud warning', 'normal update', 'fraud request'], [0,1,0,1])
        v = dict(model.named_steps['tfidf'].vocabulary_)
        score = model.predict_proba(['unseen token'])[0,1]
        self.assertTrue(np.isfinite(score))
        self.assertEqual(v, model.named_steps['tfidf'].vocabulary_)
        self.assertNotIn('unseen', v)
    def test_repeated_fit(self):
        text=['normal update', 'fraud warning', 'normal message', 'fraud request']; y=[0,1,0,1]
        a, sa=fit_model(text,y); b,sb=fit_model(text,y)
        self.assertEqual(sa,sb)
        np.testing.assert_allclose(a.predict_proba(text), b.predict_proba(text), atol=1e-8, rtol=0)

if __name__ == '__main__': unittest.main()
