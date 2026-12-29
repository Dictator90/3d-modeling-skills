"""Numerical integration tests for registered evidence and optional features."""
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image,ImageDraw
from review import review
from reference_qa import compare,gradient

class Registered(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.cfg=dict(image_size=[32,32],visible_width_px=30)
        im=Image.new("L",(32,32))
        ImageDraw.Draw(im).line((5,21,25,21),fill=255,width=1)
        im.save(self.base/"mask.png")

    def write(self,name,data):
        path=self.base/name
        path.write_text(json.dumps(data))
        return path

    def plan(self,rule):
        self.write("manifest.json",self.cfg)
        return self.write("plan.json",dict(asset="part",fixed=["manifest.json","mask.png"],
            manifest="manifest.json",stages={"shape":rule}))

    def test_different_trace_same_roi(self):
        f=dict(name="rim",candidate_mask="mask.png",reference_polylines=[[[5,5],[25,5]]])
        self.cfg["features"]=[f]
        plan=self.plan({"rim":{"max":2}})
        for i,y in enumerate([5,21]):
            f["reference_polylines"]=[[[5,y],[25,y]]]
            name=f"result{i}.json"
            self.write(name,compare(self.cfg,self.base))
            c=self.write("input.json",dict(stage="shape",visual="pass",note="fixture",
                                           evidence=["mask.png"],contours=name))
            if i==0:
                self.assertFalse(review(plan,c)["passed"])
            else:
                with self.assertRaisesRegex(ValueError,"registration"):review(plan,c)

    def test_wrong_candidate(self):
        im=Image.new("L",(32,32))
        ImageDraw.Draw(im).line((5,5,25,5),fill=255,width=1)
        im.save(self.base/"other.png")
        self.cfg["features"]=[dict(name="rim", candidate_mask="other.png",
                                   reference_polylines=[[[5,5],[25,5]]])]
        plan=self.plan({"rim":{"max":2}})
        self.write("metrics.json",compare(self.cfg,self.base))
        record=dict(stage="shape",visual="pass",note="fixture",contours="metrics.json")
        with self.assertRaisesRegex(ValueError,"candidate mask"):
            review(plan,self.write("wrong.json",dict(record,evidence=["mask.png"])))
        good=self.write("correct.json",dict(record,evidence=["other.png"]))
        self.assertTrue(review(plan,good)["passed"])

    def test_no_overwrite(self):
        path=self.base/"mask.png"
        before=path.read_bytes()
        with self.assertRaises(FileExistsError):gradient(path,path,.7)
        self.assertEqual(before,path.read_bytes())

    def test_landmarks_only(self):
        self.cfg["landmarks"]=[dict(name="tip",reference=[5,5],candidate=[5,5])]
        self.check_simple()

    def test_silhouette_only(self):
        self.cfg["silhouette"]=dict(reference_mask="mask.png",candidate_mask="mask.png")
        self.check_simple()

    def check_simple(self):
        plan=self.plan({"distance":{"max":2}})
        self.write("metrics.json",compare(self.cfg,self.base))
        c=self.write("input.json",dict(stage="shape",visual="pass",note="fixture",
            evidence=["mask.png"],values={"distance":0},contours="metrics.json"))
        self.assertTrue(review(plan,c)["passed"])

if __name__=="__main__":
    unittest.main()
