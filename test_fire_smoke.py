import unittest
import numpy as np
from fire_smoke_model import decode_predictions, SceneEvidence, possible_flame_colors, merge_scene_alerts, SceneMonitor
from smoke_visual import SmokeVisual

class SceneTest(unittest.TestCase):
    def test_decode_class_order_and_nms(self):
        out=np.zeros((1,6,4),dtype=np.float32)
        out[0,:,0]=[160,150,100,80,.90,.02]
        out[0,:,1]=[162,150,100,80,.80,.02]
        out[0,:,2]=[400,200,80,100,.02,.92]
        out[0,:,3]=[80,60,30,30,.01,.02]
        boxes=decode_predictions(out,640,480,1)
        self.assertEqual([b['label'] for b in boxes],['smoke','fire'])
        self.assertEqual(boxes[0]['box'][0],.1719)
    def test_distinct_results_and_stale(self):
        e=SceneEvidence()
        smoke=[{'label':'smoke'}]
        self.assertFalse(e.update((0,smoke))['smoke'])
        self.assertFalse(e.update((0,smoke))['smoke'])
        self.assertTrue(e.update((1,smoke))['smoke'])
        self.assertTrue(e.update((2,[]))['smoke'])
        self.assertFalse(e.update((3,[]))['smoke'])
        self.assertIsNone(e.update(None)['smoke'])
    def test_warning_no_face_required_and_no_duplicate(self):
        out=merge_scene_alerts([{'code':'SMOKING'}],{'source':'AI','smoke':True,'fire':True})
        self.assertEqual(len(out),2)
        self.assertTrue(all(a['object_only'] for a in out))
        self.assertEqual(out[1]['code'],'FIRE_HAZARD')
        self.assertEqual(out[1]['severity'],'CRITICAL')
    def test_static_images_no_landmarks(self):
        class Worker:
            i=0
            def update(self,now,frame):
                return (now,[{'label':'fire'},{'label':'smoke'}]),'Fire/smoke AI ready'
        m=SceneMonitor(Worker());img=np.zeros((72,96,3),dtype=np.uint8)
        self.assertFalse(m.update(0,img)['fire'])
        state=m.update(.5,img)
        self.assertTrue(state['fire'])
        self.assertTrue(state['smoke'])
        self.assertEqual(state['source'],'AI')
    def test_fallback_white_haze_without_face(self):
        y,x=np.indices((72,96));bg=80+40*((x+y)%2)+15*np.sin(x*.5)
        clean=np.stack([bg-12,bg,bg+12],axis=2).clip(0,255).astype(np.uint8)
        alpha=.65*np.exp(-((x-47)**2/90+(y-36)**2/100))
        smoke=(clean*(1-alpha[:,:,None])+200*alpha[:,:,None]).astype(np.uint8)
        d=SmokeVisual(full_frame=True)
        for i in range(8):d.update(i*.21,clean,None)
        for i in range(8,15):flag=d.update(i*.21,smoke,None)
        self.assertIs(flag,True)
    def test_flame_fallback(self):
        img=np.zeros((72,96,3),dtype=np.uint8)
        self.assertFalse(possible_flame_colors(img))
        img[24:36,24:36]=[25,110,230]
        img[28:32,28:32]=[80,200,250]
        self.assertTrue(possible_flame_colors(img))
        self.assertFalse(possible_flame_colors(np.full((72,96,3),[25,110,230],dtype=np.uint8)))

if __name__=='__main__':unittest.main()
