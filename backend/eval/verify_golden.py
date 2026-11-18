"""Check that every gold phrase in golden_set.json occurs in the text of its gold act's current PDFs."""
import json, os, re, sys
import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
REG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "registry.json")


def norm(t: str) -> str:
    t = t.lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = re.sub(r"-\s*\n\s*", "", t)
    return re.sub(r"\s+", " ", t)


def main():
    reg = json.load(open(REG, encoding="utf-8"))
    by_act = {}
    for e in reg.values():
        by_act.setdefault(e["act_name"], []).append(e["source_pdf_path"])
    cache = {}
    bad = 0
    for q in json.load(open(os.path.join(HERE, "golden_set.json"), encoding="utf-8")):
        for act in q["gold_acts"]:
            if act not in by_act:
                print(f"{q['id']}: act not in registry: {act}"); bad += 1; continue
            if act not in cache:
                cache[act] = " ".join(norm("".join(p.get_text() for p in pymupdf.open(os.path.join(ROOT, path)))) for path in by_act[act])
        for ph in q["gold_phrases"]:
            if not any(norm(ph) in cache.get(a, "") for a in q["gold_acts"]):
                print(f"{q['id']}: phrase NOT found: {ph!r}"); bad += 1
    print("problems:", bad)


if __name__ == "__main__":
    main()
