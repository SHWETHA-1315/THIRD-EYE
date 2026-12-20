import tempfile
import unittest
from pathlib import Path
from seatbelt_classifier import interpret,SeatbeltMonitor,LABELS
from train_seatbelt import validate_dataset

class InterpretationTest(unittest.TestCase):
    labels=['belt_ltr','belt_rtl','no_belt','unknown']
    def test_both_orientations(self):
        self.assertEqual(interpret([.91,.03,.03,.03],self.labels),(True,'Appears fastened','Upper-left to lower-right'))
        self.assertEqual(interpret([.03,.9,.04,.03],self.labels),(True,'Appears fastened','Upper-right to lower-left'))
    def test_absence_requires_explicit_class(self):
        self.assertIs(interpret([.02,.03,.92,.03],self.labels)[0],False)
        self.assertIsNone(interpret([.03,.03,.04,.9],self.labels)[0])
        self.assertIsNone(interpret([.24,.25,.26,.25],self.labels)[0])
        self.assertIsNone(interpret([float('nan'),.3,.3,.4],self.labels)[0])
    def test_not_installed(self):
        with tempfile.TemporaryDirectory() as d,SeatbeltMonitor(Path(d)/'model.onnx') as m:
            self.assertFalse(m.installed)
            self.assertEqual(m.update(0,None,None)[3],False)

class DatasetTest(unittest.TestCase):
    def test_split_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for split in ('train','val','test'):
                for cls in LABELS:
                    dest=root/split/cls;dest.mkdir(parents=True)
                    (dest/f'{split}-session__{cls}.jpg').write_bytes((split+cls).encode())
            self.assertEqual(validate_dataset(root,1,1)['train']['no_belt'],1)
            p=root/'test'/'no_belt'/'test-session__no_belt.jpg'
            p.write_bytes((root/'train'/'no_belt'/'train-session__no_belt.jpg').read_bytes())
            with self.assertRaisesRegex(ValueError,'Duplicate'):validate_dataset(root,1,1)
            p.write_bytes(b'new-distinct')
            p.rename(p.with_name('train-session__no_belt.jpg'))
            with self.assertRaisesRegex(ValueError,'shared'):validate_dataset(root,1,1)

if __name__=='__main__':unittest.main()
