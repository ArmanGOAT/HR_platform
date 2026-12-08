import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import store  # noqa: E402
import worker  # noqa: E402


class NextStepTest(unittest.TestCase):
    def test_retries_then_dead(self):
        self.assertEqual(worker.next_step(1), "retry")
        self.assertEqual(worker.next_step(2), "retry")
        self.assertEqual(worker.next_step(3), "dead")
        self.assertEqual(worker.next_step(4), "dead")


class KindTest(unittest.TestCase):
    def test_content_types(self):
        kinds = store.KIND_BY_CONTENT_TYPE
        self.assertEqual(kinds["application/pdf"], "pdf")
        self.assertEqual(kinds["image/png"], "png")
        self.assertEqual(kinds["image/jpeg"], "jpg")
        self.assertEqual(
            kinds["application/vnd.openxmlformats-officedocument.wordprocessingml.document"], "docx")

    def test_same_as_gateway(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
        from app.files import CONTENT_TYPES  # the gateway writes these ContentTypes
        self.assertEqual({v: k for k, v in CONTENT_TYPES.items()}, store.KIND_BY_CONTENT_TYPE)


if __name__ == "__main__":
    unittest.main()
