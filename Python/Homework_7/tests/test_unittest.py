"""Five independent unittest cases, as required by the assignment."""
import unittest
from text_utils import is_palindrome


class TestPalindrome(unittest.TestCase):
    def test_simple(self):
        self.assertTrue(is_palindrome("топот"))

    def test_phrase_with_punctuation(self):
        self.assertTrue(is_palindrome("А роза упала на лапу Азора!"))

    def test_not_palindrome(self):
        self.assertFalse(is_palindrome("Python"))

    def test_empty(self):
        self.assertTrue(is_palindrome(""))

    def test_mixed_case(self):
        self.assertTrue(is_palindrome("KaYaK"))


if __name__ == "__main__":
    unittest.main()
