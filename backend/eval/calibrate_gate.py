"""Gate calibration on queries kept separate from golden_set.json (so the test set is not tuned on)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from dotenv import load_dotenv
load_dotenv(".env")
from services import retriever as r  # noqa: E402

CALIBRATION = [
    ("in", "national", ["patent"], "How do I request examination of a patent application in India?"),
    ("in", "national", ["patent"], "Who can oppose the registration of a trade mark?"),
    ("in", "national", ["patent"], "Does copyright subsist in sound recordings?"),
    ("in", "national", ["biodiversity"], "What are the NBA benefit sharing guidelines for commercial utilisation?"),
    ("in", "national", ["regulatory"], "What conditions apply to a licence for manufacturing Ayurvedic drugs?"),
    ("in", "international", ["international_ip"], "What does TRIPS say about compulsory licensing of patents?"),
    ("out", "national", [], "Which is the best smartphone to buy this year?"),
    ("out", "national", [], "How do I fix a flat bicycle tyre?"),
    ("out", "national", [], "Who is the chief minister of Kerala?"),
    ("out", "national", [], "Translate good morning into French."),
    ("out", "national", [], "What are the symptoms of dengue fever?"),
    ("out", "national", [], "Train timings from Delhi to Mumbai"),
]

if __name__ == "__main__":
    for kind, j, d, q in CALIBRATION:
        ch = r.retrieve(q, jurisdiction=j, domains=d, k=8)
        print(kind, round(max(c["similarity"] for c in ch), 4), ch[0]["metadata"]["act_name"][:40], "|", q[:55])
