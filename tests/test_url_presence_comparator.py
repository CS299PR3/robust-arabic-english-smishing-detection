import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from url_presence_comparator import url_presence_comparator

class URLPresenceTests(unittest.TestCase):
    def test_https(self):
        self.assertEqual(url_presence_comparator('Read https://library.example'), 1)
    def test_http(self):
        self.assertEqual(url_presence_comparator('http://library.example'), 1)
    def test_www(self):
        self.assertEqual(url_presence_comparator('WWW.library.example'), 1)
    def test_no_url(self):
        self.assertEqual(url_presence_comparator('Your appointment is confirmed.'), 0)
    def test_arabic_no_url(self):
        self.assertEqual(url_presence_comparator('تم تأكيد الموعد'), 0)
    def test_bare_domain_out_of_scope(self):
        self.assertEqual(url_presence_comparator('library.example'), 0)
    def test_invalid_type(self):
        with self.assertRaises(TypeError):
            url_presence_comparator(None)

if __name__ == '__main__':
    unittest.main(verbosity=2)
