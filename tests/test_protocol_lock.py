import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from protocol_lock import CODE, CONFIG, tracked_files, validate_args, verify_files, verify_model


class ProtocolLockTests(unittest.TestCase):
    def test_detects_changed_added_and_removed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in CODE:
                (root / name).write_text('original')
            (root / 'methods').mkdir()
            path = root / 'methods' / 'level1.py'
            path.write_text('original')
            lock = {'files': tracked_files(root)}
            verify_files(lock, root)
            path.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'level1.py'):
                verify_files(lock, root)
            path.write_text('original')
            (root / 'methods' / 'extra.py').write_text('extra')
            with self.assertRaisesRegex(ValueError, 'extra.py'):
                verify_files(lock, root)
            (root / 'methods' / 'extra.py').unlink()
            path.unlink()
            with self.assertRaisesRegex(ValueError, 'level1.py'):
                verify_files(lock, root)

    def test_config_and_model_are_checked(self):
        lock = {'config': CONFIG, 'model': {'digest': 'abc'}}
        args = argparse.Namespace(**CONFIG, problem=None)
        validate_args(lock, args)
        args.seed = 7
        with self.assertRaisesRegex(ValueError, 'seed'):
            validate_args(lock, args)
        with patch('protocol_lock.model_id', return_value={'digest':'abc'}):
            verify_model(lock)
        with patch('protocol_lock.model_id', return_value={'digest':'changed'}):
            with self.assertRaises(ValueError):
                verify_model(lock)
