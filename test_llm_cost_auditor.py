import json, os, tempfile, unittest
import llm_cost_auditor as lca


class TestLLMCostAuditor(unittest.TestCase):
    def test_calc_cost_cached(self):
        c = lca.calc_cost("gpt-4o", 1_000_000, 1_000_000, 500_000)
        self.assertAlmostEqual(c, 0.5 * 2.50 + 0.5 * 1.25 + 10.00, places=5)

    def test_prefix_match(self):
        self.assertEqual(lca.resolve_price("claude-3-7-sonnet-20250219"), lca.MODEL_PRICING["claude-3-7-sonnet"])

    def test_jsonl_audit(self):
        rows = [
            {"model": "gpt-4o", "route": "summarize", "usage": {"prompt_tokens": 2000, "completion_tokens": 500}},
            {"model": "deepseek-chat", "route": "classify", "usage": {"prompt_tokens": 1000, "completion_tokens": 100}},
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
            path = f.name
        try:
            res = lca.audit_records(lca.load_records(path))
            self.assertEqual(res["total_calls"], 2)
            self.assertGreater(res["by_route"]["summarize"]["cost"], res["by_route"]["classify"]["cost"])
        finally:
            os.unlink(path)

    def test_csv_audit(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("model,route,input_tokens,output_tokens,cached_tokens\n")
            f.write("grok-3-mini,chat,10000,2000,0\n")
            path = f.name
        try:
            res = lca.audit_records(lca.load_records(path))
            self.assertEqual(res["total_calls"], 1)
            self.assertAlmostEqual(res["total_cost_usd"], 0.004, places=5)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
