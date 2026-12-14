"""Headless end-to-end test of every Streamlit page using Streamlit's own AppTest harness.

Runs the real page scripts, clicks the real buttons, and fails on any exception shown in the app.
No browser and no API key needed (answers fall back to extractive mode).

Run:  python test_app.py
"""
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252

from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.pop("LLM_API_KEY", None)
TIMEOUT = 300


def no_errors(at, where):
    errs = [e.value for e in at.exception] + [e.value for e in at.error]
    assert not errs, f"{where}: {errs}"


def text_of(at):
    return " ".join(str(m.value) for m in at.markdown) + " " + " ".join(str(c.value) for c in at.caption)


def test_main_page_demo_paper_flow():
    at = AppTest.from_file("research_assistant.py", default_timeout=TIMEOUT).run()
    no_errors(at, "main page load")
    demo = [b for b in at.button if "Demo Paper" in b.label]
    assert demo, "demo-paper button missing"
    demo[0].click().run()
    process = [b for b in at.button if "Process & Analyze" in b.label]
    process[0].click().run()
    no_errors(at, "after processing demo paper")
    assert len(at.tabs) >= 6, "analysis tabs not shown"
    assert "Related papers in our Research Library" in text_of(at) or any(
        "Related papers" in str(s.value) for s in at.subheader), "OwnRAG related-papers section missing"
    print("   main page: demo paper processed, 6 tabs rendered, library section present")


def test_research_library_page():
    at = AppTest.from_file("pages/1_📚_Research_Library.py", default_timeout=TIMEOUT).run()
    no_errors(at, "library load")
    at.text_input(key="lib_q").input("How does LoRA compare with adapters and prefix tuning?").run()
    no_errors(at, "library in-domain question")
    t = text_of(at)
    import re
    assert re.search(r"\[\d+\]", t), "no citation in answer"
    assert "****" not in t, "broken (nested) highlight markdown"
    assert "Not found in the library" not in t, "in-domain question was refused"
    at.text_input(key="lib_q").input("What is the recipe for chocolate cake?").run()
    no_errors(at, "library off-topic question")
    assert "Not found in the library" in text_of(at), "off-topic question was not refused"
    at.text_input(key="lib_q").input("hallucination").run()                # single-word query (was a bug)
    no_errors(at, "library one-word question")
    assert "Evidence" in text_of(at) or any("Evidence" in str(s.value) for s in at.markdown)
    for i, label in enumerate(at.selectbox[0].options):                      # every retriever option works
        at.selectbox[0].select_index(i).run()
        no_errors(at, f"library mode {label}")
        assert "Evidence" in text_of(at), f"no evidence for mode {label}"
    print(f"   library: cited answer, off-topic refusal, 1-word query, {len(at.selectbox[0].options)} retriever modes")


def test_rag_lab_page():
    at = AppTest.from_file("pages/2_🧪_RAG_Lab.py", default_timeout=TIMEOUT).run()
    no_errors(at, "rag lab load")
    assert len(at.tabs) == 4
    assert len(at.dataframe) >= 2, "evaluation tables missing"
    at.text_input[0].input("contrastive learning for sentence embeddings").run()
    no_errors(at, "rag lab live comparison")
    print(f"   RAG Lab: 4 tabs, {len(at.dataframe)} tables, live comparison ran")


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        print(f"RUN  {t.__name__}")
        t()
        print(f"PASS {t.__name__}")
    print(f"\nAll {len(tests)} app tests passed.")
