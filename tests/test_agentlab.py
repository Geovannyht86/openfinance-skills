import unittest
from agentlab.evaluate import evaluate

class EvaluationTests(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(evaluate([{"id":"a"}],{})[0]["status"],"missing")
    def test_terms(self):
        case={"id":"a","expected":["risk","evidence"],"forbidden":["guaranteed"]}
        result=evaluate([case],{"a":"Risk guaranteed"})[0]
        self.assertEqual(result["missing_terms"],["evidence"])
        self.assertEqual(result["flagged_terms"],["guaranteed"])
        self.assertEqual(result["status"],"review_required")
