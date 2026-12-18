import unittest
from types import SimpleNamespace
import numpy as np
from smoke_visual import SmokeVisual
from advanced import Advanced
from test_advanced import sample,C
from driving import Signals

class SmokeTest(unittest.TestCase):
    def setUp(self):
        y,x=np.indices((72,96))
        bg=80+40*((x+y)%2)+15*np.sin(x*.5)
        self.clean=np.stack([bg-12,bg,bg+12],axis=2).clip(0,255).astype(np.uint8)
        self.pts=[SimpleNamespace(x=x,y=y) for x,y in [(.35,.26),(.60,.26),(.60,.65),(.35,.65)]]
        alpha=.65*np.exp(-((x-47)**2/90+(y-36)**2/100))
        self.plume=(self.clean*(1-alpha[:,:,None])+200*alpha[:,:,None]).astype(np.uint8)

    def warm(self, detector):
        for i in range(8):
            detector.update(i*.21,self.clean,self.pts)

    def test_local_translucent_haze_and_clear(self):
        d=SmokeVisual();self.warm(d)
        for i in range(8,15):
            seen=d.update(i*.21,self.plume,self.pts)
        self.assertIs(seen,True)
        for i in range(15,22):
            seen=d.update(i*.21,self.clean,self.pts)
        self.assertIs(seen,False)
        self.assertIsNone(d.update(5,self.clean,[]))

    def test_global_light_and_opaque_object(self):
        d=SmokeVisual();self.warm(d)
        bright=np.clip(self.clean.astype(float)+35,0,255).astype(np.uint8)
        self.assertIsNot(d.update(8*.21,bright,self.pts),True)
        d=SmokeVisual();self.warm(d)
        opaque=self.clean.copy();opaque[24:47,35:55]=[0,0,245]
        for i in range(8,15):
            seen=d.update(i*.21,opaque,self.pts)
        self.assertIsNot(seen,True)

    def test_local_alert_independent_of_model(self):
        a=Advanced();sig=Signals(face_valid=True)
        for i in range(15):
            r,alerts=a.update(i*.1,sample(),{**C,'visual_smoke':True},90,100,sig,False)
        self.assertTrue(r['smoking'])
        self.assertTrue(r['smoking_visual'])
        smoke=[x for x in alerts if x['code']=='SMOKING']
        self.assertEqual(len(smoke),1)
        self.assertIn('vapour',smoke[0]['message'])
        for i in range(15,25):
            r,alerts=a.update(i*.1,sample(),{**C,'visual_smoke':True,'smoking':True},90,100,sig,True)
        self.assertEqual(sum(x['code']=='SMOKING' for x in alerts),1)
        r,alerts=a.update(2.5,sample(),{**C,'visual_smoke':False,'smoking':False},90,100,sig,True)
        self.assertNotIn('SMOKING',[x['code'] for x in alerts])

if __name__=='__main__':unittest.main()
