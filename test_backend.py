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
            [{"url": "https://example.org/legal", "text": "123 456 789"}],
            [{"url": "https://example.org/book", "text": "Select your dates"}],
            [],
        ],
    ), patch.object(
        b, "registry", return_value=("https://example.org", matches or [])
    ), patch.object(
        b,
        "ai",
        side_effect=[
            {"index": 0},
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
        return b.run(rows, "fake", "fake", lambda x: None)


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


if __name__ == "__main__":
    unittest.main()
