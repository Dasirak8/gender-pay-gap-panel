import hashlib
import tempfile
import unittest
from pathlib import Path

from analysis import fetch_locked, parse, scoped_sha


HEADER = 'EmployerId,DiffMedianHourlyPercent,EmployerSize,ResponsiblePerson\n'


class InputTests(unittest.TestCase):
    def test_normalizes_exact_decimals_and_discards_contact_fields(self):
        rows = parse((HEADER + '3,1.234567891,250 to 499,ignored\n1,-0.000,Not Provided,ignored\n').encode())
        self.assertEqual(rows, [(1, 0, 'Not Provided'), (3, 1234567891, '250 to 499')])

    def test_scoped_hash_ignores_order_and_contact_but_detects_value_drift(self):
        def digest(text):
            return scoped_sha(parse((HEADER + text).encode()))

        a = digest('1,2.0,250 to 499,first\n2,0,250 to 499,second\n')
        self.assertEqual(a, digest('2,-0.00,250 to 499,third\n1,2,250 to 499,edited\n'))
        self.assertNotEqual(a, digest('2,0,250 to 499,third\n1,2.000000001,250 to 499,edited\n'))

    def test_rejects_duplicate_keys_and_bad_values(self):
        for body in ('1,2,250 to 499,x\n01,3,250 to 499,x\n',
                     '1,NaN,250 to 499,x\n', '1,,250 to 499,x\n',
                     '1,0.0000000001,250 to 499,x\n', '1,3,unknown,x\n'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse((HEADER + body).encode())

    def test_fresh_acquisition_and_drift_leave_cache_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            publisher = root / 'publisher.csv'
            target = root / 'cache' / 'sample.csv'
            original = (HEADER + '1,2.0,250 to 499,first\n').encode()
            publisher.write_bytes(original)
            lock = {'url': publisher.as_uri(), 'rows': 1, 'scoped_sha256': scoped_sha(parse(original))}
            self.assertEqual(fetch_locked(lock, target), [(1, 2_000_000_000, '250 to 499')])
            self.assertEqual(hashlib.sha256(target.read_bytes()).digest(), hashlib.sha256(original).digest())
            target.write_bytes((HEADER + '1,3.0,250 to 499,first\n').encode())
            changed = target.read_bytes()
            with self.assertRaisesRegex(ValueError, 'drift'):
                fetch_locked(lock, target)
            self.assertEqual(target.read_bytes(), changed)
            publisher.write_bytes(changed)
            rejected = root / 'other' / 'sample.csv'
            with self.assertRaisesRegex(ValueError, 'drift'):
                fetch_locked(lock, rejected)
            self.assertFalse(rejected.exists())
