"""Behavioral tests for review.py. Run with python -B scripts/test_review.py."""
import json
import tempfile
import unittest
from pathlib import Path
from review import review


class TestReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "plan.json"
        self.camera = {"crop": [0, 0, 480, 640]}
        self.write("camera.json", self.camera)
        self.write("actual.json", self.camera)
        self.spec = dict(asset="test", fixed=["camera.json"], camera="camera.json",
                         stages={"shape":{"iou":{"min":0.9,"drift":0.01}},
                                 "detail":{"rim":{"max":5},"trim":{"max":2,"critical":False}}})
        self.write("plan.json", self.spec)

    def write(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj), encoding="utf8")
        return path

    def submit(self, stage="shape", **more):
        record = dict(stage=stage, note="fixture", visual="pass", camera="actual.json",
                      evidence=["actual.json"], values={"iou":0.96})
        record.update(more)
        return review(self.plan, self.write("candidate.json",record))

    def test_skip_and_return(self):
        with self.assertRaises(ValueError):
            self.submit("detail", values={"rim":2})
        self.assertEqual(self.submit()["next"],"detail")
        r = self.submit("detail",values={"rim":3})
        self.assertTrue(r["passed"])
        self.assertEqual(r["warnings"],["trim"])
        self.assertIsNone(review(self.plan)["next"])
        self.assertEqual(self.submit()["next"],"detail")
        self.assertEqual(review(self.plan)["completed"],["shape"])

    def test_regression_even_within_limits(self):
        self.submit()
        r = self.submit(values={"iou":0.92})
        self.assertFalse(r["passed"])
        self.assertIn("worse_than_previous",r["details"]["iou"]["flags"])
        r = self.submit(values={"iou":0.93})
        self.assertIn("worse_than_accepted",r["details"]["iou"]["flags"])
        self.assertTrue(self.submit(values={"iou":0.955})["passed"])
        self.assertEqual(review(self.plan)["revisions"],4)

    def test_missing_and_uninspected(self):
        self.assertFalse(self.submit(visual="pending")["passed"])
        self.assertFalse(self.submit(values={})["passed"])
        with self.assertRaises(ValueError):
            self.submit(values={"iou":float("nan")})
        with self.assertRaises(ValueError):
            self.submit(evidence=["absent"])

    def test_calibration_and_limits_locked(self):
        self.submit()
        self.write("actual.json",{"crop":[20,0,480,640]})
        with self.assertRaises(ValueError):
            self.submit()
        self.spec["stages"]["shape"]["iou"]["min"]=0.3
        self.write("plan.json",self.spec)
        with self.assertRaises(ValueError):
            review(self.plan)

    def test_two_directions_and_missing(self):
        self.submit()
        pair = {"reference_to_model":{"status":"measured","rmse_px":2},
                "model_to_reference":{"status":"measured","rmse_px":6}}
        self.write("errors.json",{"features":{"rim":pair}})
        r = self.submit("detail",values={},contours="errors.json")
        self.assertEqual(r["details"]["rim"]["value"],6)
        self.assertFalse(r["passed"])
        pair["model_to_reference"]={"status":"missing_feature"}
        self.write("missing.json",{"features":{"rim":pair}})
        r = self.submit("detail",values={},contours="missing.json")
        self.assertIn("missing",r["details"]["rim"]["flags"])

    def test_evidence_integrity(self):
        d=self.root/"v01"
        d.mkdir()
        (d/"result.txt").write_text("ok")
        self.spec["stages"].pop("detail")
        self.spec.pop("camera")
        self.write("plan.json",self.spec)
        c=self.write("v01/shape.json",dict(stage="shape",visual="pass",note="fixture",
               evidence=["result.txt"],values={"iou":1}))
        review(self.plan,c)
        self.assertTrue(review(self.plan)["ready"])
        (d/"result.txt").write_text("new")
        self.assertFalse(review(self.plan)["ready"])
        (d/"result.txt").unlink()
        status=review(self.plan)
        self.assertFalse(status["evidence_intact"])
        self.assertEqual(status["completed"],["shape"])
        with self.assertRaises(ValueError):review(self.plan,c)

    def test_damaged_history(self):
        self.submit()
        self.submit()
        self.write("plan.history/000001.json",{})
        with self.assertRaises((ValueError, KeyError)):
            review(self.plan)


if __name__ == "__main__":
    unittest.main()
