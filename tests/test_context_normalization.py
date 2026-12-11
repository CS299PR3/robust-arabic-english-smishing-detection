"""Unit tests, including an explicitly documented known limitation."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from normalization import normalize_sms, ZWSP


class ContextTests(unittest.TestCase):
    def test_arabic_within_word(self):
        self.assertEqual(normalize_sms('حس' + ZWSP + 'اب'), 'حساب')

    def test_english_within_word(self):
        self.assertEqual(normalize_sms('ac' + ZWSP + 'count'), 'account')

    def test_consecutive_invisibles(self):
        self.assertEqual(normalize_sms('ac' + ZWSP*2 + 'count'), 'account')

    def test_number_boundary(self):
        self.assertEqual(normalize_sms('code' + ZWSP + '1234'), 'code' + ZWSP + '1234')

    def test_numeric_boundary(self):
        self.assertEqual(normalize_sms('12' + ZWSP + '34'), '12' + ZWSP + '34')

    def test_mixed_boundary(self):
        self.assertEqual(normalize_sms('حساب' + ZWSP + 'account'), 'حساب' + ZWSP + 'account')

    def test_normal_space(self):
        self.assertEqual(normalize_sms('account update'), 'account update')

    def test_other_controls_not_removed(self):
        self.assertEqual(normalize_sms('a\u200db'), 'a\u200db')

    def test_homoglyph_not_mapped(self):
        self.assertEqual(normalize_sms('\u0430'), '\u0430')

    def test_standard_rules(self):
        self.assertEqual(normalize_sms('إيــــداع  ACCOUNT'), 'ايداع account')

    def test_comparator_modes(self):
        s = 'code' + ZWSP + '1234'
        self.assertEqual(normalize_sms(s, 'E2+'), 'code1234')
        self.assertEqual(normalize_sms(s, 'E2++'), 'code 1234')
        self.assertEqual(normalize_sms(s, 'E2'), s)
        self.assertEqual(normalize_sms(s, 'E1'), s)

    @unittest.expectedFailure
    def test_known_same_script_word_boundary(self):
        self.assertEqual(normalize_sms('account' + ZWSP + 'update'), 'account update')

    @unittest.expectedFailure
    def test_known_arabic_word_boundary(self):
        self.assertEqual(normalize_sms('تم' + ZWSP + 'التحديث'), 'تم التحديث')


if __name__ == '__main__':
    unittest.main(verbosity=2)
