import unittest
import tempfile
import json
from pathlib import Path
import numpy as np
from train_fire_smoke import prepare_dataset, labels_from_yaml
from fire_smoke_model import custom_model_info, sha256_file, decode_predictions

class TrainingTests(unittest.TestCase):
    def create_fixture(self,root):
        (root/'data.yaml').write_text('names: [smoke, fire]\nnc: 2\n')
        for split in ('train','valid','test'):
            d=root/split/'images';l=root/split/'labels'
            d.mkdir(parents=True);l.mkdir(parents=True)
            for cls in (0,1):
                (d/f'{cls}.jpg').write_bytes(b'fixture')
                (l/f'{cls}.txt').write_text(f'{cls} .5 .5 .2 .2\n')
    def test_presplit_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'data';root.mkdir();self.create_fixture(root)
            result,names=prepare_dataset(root,Path(tmp)/'out.yaml')
            self.assertEqual(names,('smoke','fire'))
            import yaml
            data=yaml.safe_load(result.read_text())
            self.assertEqual(len(Path(data['test']).read_text().splitlines()),2)
            self.assertIn('/valid/images',Path(data['val']).read_text())
    def test_invalid_zero_size_image_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'data';root.mkdir();self.create_fixture(root)
            bad=root/'train'/'images'/'AoF05470.jpg'
            bad.write_bytes(b'fixture')
            # A valid object plus a zero-size object: exclude the whole image.
            (root/'train'/'labels'/'AoF05470.txt').write_text('1 .5 .5 .2 .2\n0 .55859375 .466666 0.0 0.0\n')
            original=(root/'train'/'labels'/'AoF05470.txt').read_bytes()
            result,_=prepare_dataset(root,Path(tmp)/'out.yaml')
            listing=(Path(tmp)/'train_images.txt').read_text()
            self.assertNotIn('AoF05470',listing)
            self.assertEqual(len(listing.splitlines()),2)
            report=json.loads((Path(tmp)/'invalid_labels.json').read_text())
            self.assertEqual(len(report),1)
            self.assertIn('0.0 0.0',report[0]['reason'])
            self.assertEqual((root/'train'/'labels'/'AoF05470.txt').read_bytes(),original)
    def test_class_yaml_reversed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'data.yml';p.write_text('names: {0: fire, 1: smoke}')
            self.assertEqual(labels_from_yaml(tmp),('fire','smoke'))
    def test_missing_yaml_requires_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):labels_from_yaml(tmp)
    def test_custom_manifest_hash_and_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'custom.onnx';p.write_bytes(b'fixture')
            m=p.with_suffix('.json')
            m.write_text(json.dumps({'schema':1,'size':640,'letterbox':'center',
                'labels':['fire','smoke'],'sha256':sha256_file(p)}))
            self.assertEqual(custom_model_info(p)['labels'],['fire','smoke'])
            p.write_bytes(b'changed')
            self.assertIsNone(custom_model_info(p))
    def test_center_letterbox_and_class_order(self):
        out=np.zeros((1,6,1),dtype=np.float32)
        # 640x480 source centered vertically in 640x640: 80px pad.
        out[0,:,0]=[40,120,40,40,.9,.05]
        boxes=decode_predictions(out,640,480,1,labels=('fire','smoke'),pad=(0,80))
        self.assertEqual(boxes[0]['label'],'fire')
        self.assertAlmostEqual(boxes[0]['box'][1],20/480,places=4)
if __name__=='__main__':unittest.main()
