import unittest
from unittest.mock import patch
import backend as b


def sample():
    return {
        "Company": "Example Tours",
        "SIREN": "123456789",
        "HQ municipality": "Nice",
        "Commercial dissemination objection": "False",
        "Industry": "Travel agencies",
        "NAF": "79.11Z",
        "Pilot group": "ETI",
    }


def simulate(matches=None, quote="Select your dates"):
    rows = [
        sample(),
        dict(
            sample(),
            SIREN="111111111",
            **{"Commercial dissemination objection": "True"}
        ),
    ]
    with patch.object(
        b,
        "search",
        side_effect=[

            [{"url": "https://example.org/book", "text": "Select your dates"}],
            [],
        ],
    ), patch.object(
        b, "registry", return_value=("https://example.org", matches or [])
    ), patch.object(
        b,
        "ai",
        side_effect=[
            {
                "index": 0,
                "quote": quote,
                "Service": "Self-service",
                "Observed": "Select dates",
                "Proposed_MCP_use": "Search dates",
                "Business_opportunity": "Search",
            },
            {"pitch": "Could we help?"},
        ],
    ):
        url="https://example.org/legal"
        rows[0]["Candidates"]=[{"url":url}]
        return (b.run(rows[:1], "fake", "fake", lambda x: None, selected=url)
                +b.run(rows[1:], "fake","fake",lambda x:None))


class Tests(unittest.TestCase):
    def test_draft(self):
        a, c = simulate()
        self.assertEqual(a["Previous_score"], 10)
        self.assertEqual(a["Draft_pitch"], "Could we help?")
        self.assertEqual(c["Priority"], "Excluded")

    def test_hold(self):
        for rows in [simulate(["example"]), simulate(quote="Unsupported quotation")]:
            self.assertEqual(rows[0]["Priority"], "Verify")
            self.assertFalse(rows[0]["Draft_pitch"])

    def test_identity(self):
        with patch.object(
            b,
            "search",
            return_value=[dict(url="https://example.org", text="1234567890")],
        ):
            self.assertNotIn(
                "Priority", b.run([sample()], "fake", "fake", lambda x: None)[0]
            )


class GeminiTests(unittest.TestCase):
    def test_wait_even_when_number_matches(self):
        with patch.object(b,"search",return_value=[dict(url="https://example.org/legal",text="123 456 789")]),patch.object(b,"ai") as ai:
            result=b.run([sample()],"x","y",lambda _:None)[0]
            self.assertTrue(result["Candidates"])
            ai.assert_not_called()

    def test_one_element_array(self):
        response={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":'[{"pitch":"Check?"}]'}]}}]}
        with patch.object(b,"api",return_value=response) as api:
            self.assertEqual(b.ai("test","pitch",[],b.PITCH)["pitch"],"Check?")
            self.assertEqual(api.call_args.args[1]["generationConfig"]["responseJsonSchema"]["required"],["pitch"])

    def test_request(self):
        candidate = {"finishReason": "STOP", "content": {"parts": [
            {"thought": True, "text": "skip"},
            {"text": '{"index": 0}'}
        ]}}
        with patch.object(b, "api", return_value={"candidates": [candidate]}) as call:
            self.assertEqual(b.ai("fake-secret", "Select an index", ["source"]), {"index": 0})
            url, body, headers = call.call_args.args
            self.assertTrue(url.endswith("gemini-3.1-flash-lite:generateContent"))
            self.assertNotIn("fake-secret", url + str(body))
            self.assertEqual(headers["x-goog-api-key"], "fake-secret")
            self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")

    def test_reject_incomplete_or_invalid(self):
        for result in [{}, {"candidates": [{"finishReason": "MAX_TOKENS"}]},
                       {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "[]"}]}}]}]:
            with patch.object(b, "api", return_value=result), self.assertRaises(ValueError):
                b.ai("fake", "test", [])



class SelectionTests(unittest.TestCase):
    def record(self, number, flag):
        return dict(siren=str(number), nom_complet="Test", nature_juridique="5710",
                    etat_administratif="A", activite_principale="79.12Z",
                    categorie_entreprise="ETI", opposition_diffusion_commerciale=flag)

    @patch.object(b.time, "sleep")
    def test_skip_before_counting(self, sleep):
        page=[self.record(532321916,True),self.record(100000001,None),
              self.record(100000002,"False"),self.record(100000003,0),
              self.record(100000004,False)]
        stats={}
        with patch.object(b,"api",return_value={"results":page}):
            rows=b.companies(1,"79.12Z",lambda _:None,stats=stats)
        self.assertEqual([r["SIREN"] for r in rows],["100000004"])
        self.assertEqual(stats,dict(blocked=1,unknown=3,errors=0))

    @patch.object(b.time, "sleep")
    def test_next_page(self, sleep):
        first=[self.record(100000000+i,True) for i in range(25)]
        with patch.object(b,"api",side_effect=[{"results":first},{"results":[self.record(200000000,False)]}]) as api:
            rows=b.companies(1,"79.12Z",lambda _:None)
            self.assertIn("page=2",api.call_args.args[0])
            self.assertEqual(rows[0]["SIREN"],"200000000")

    @patch.object(b.time, "sleep")
    def test_no_eligible(self, sleep):
        r=self.record(532321916,None)
        del r["opposition_diffusion_commerciale"]
        with patch.object(b,"api",return_value={"results":[r]}):
            self.assertEqual(b.companies(1,"79.12Z",lambda _:None),[])

if __name__ == "__main__":
    unittest.main()
