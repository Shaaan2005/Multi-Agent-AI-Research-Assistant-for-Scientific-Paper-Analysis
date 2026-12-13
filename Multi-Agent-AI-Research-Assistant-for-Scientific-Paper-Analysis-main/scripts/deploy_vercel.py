"""Deploy the web app + API to Vercel in one command:  python scripts/deploy_vercel.py

Vercel installs Python packages from the root requirements.txt, which here is the heavy Streamlit
set. So this script assembles a clean copy of the repo in a temp folder, swaps in the lean files from
deploy/vercel/ (requirements.txt + vercel.json), keeps the local .vercel/ project link so it updates
the same project, and runs `vercel deploy --prod`. Needs Node (npx) and a logged-in Vercel CLI.
Set LLM_API_KEY in the Vercel dashboard, never in this repo.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_PREFIX = ("web/node_modules/", "web/dist/", "data/raw_pdfs/", "data/index/dense", "tests/", "pages/",
               "deploy/", ".streamlit/")
SKIP_EXT = (".pptx", ".zip", ".tex", ".cls", ".bib")


def files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    for f in out.splitlines():
        if f and not f.startswith(SKIP_PREFIX) and not f.endswith(SKIP_EXT) and os.path.isfile(os.path.join(ROOT, f)):
            yield f


def main():
    stage = tempfile.mkdtemp(prefix="ownrag-vercel-")
    try:
        n = 0
        for f in files():
            dst = os.path.join(stage, f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, f), dst)
            n += 1
        for name in ("requirements.txt", "vercel.json"):
            shutil.copy2(os.path.join(ROOT, "deploy", "vercel", name), os.path.join(stage, name))
        if os.path.isdir(os.path.join(ROOT, ".vercel")):
            shutil.copytree(os.path.join(ROOT, ".vercel"), os.path.join(stage, ".vercel"))
        print(f"[deploy] staged {n} files in {stage}")
        npx = "npx.cmd" if os.name == "nt" else "npx"
        return subprocess.call([npx, "--yes", "vercel@latest", "deploy", "--prod", "--yes", *sys.argv[1:]], cwd=stage)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
