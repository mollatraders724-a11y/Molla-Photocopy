"""
Molla QuickDrop Windows Print Agent
Run this on the shop Windows PC. It prints ONLY jobs approved in the admin dashboard.
Install: py -m pip install -r requirements-agent.txt
Install SumatraPDF and set SUMATRA_PDF_EXE if it is not in the default location.
"""
import os, time, tempfile, pathlib, logging
import requests
from urllib.parse import urlparse

SERVER_URL = os.environ.get("QUICKDROP_URL", "").rstrip("/")
TOKEN = os.environ.get("PRINT_AGENT_TOKEN", "")
POLL_SECONDS = int(os.environ.get("PRINT_POLL_SECONDS", "8"))
SUMATRA = os.environ.get("SUMATRA_PDF_EXE", r"C:\Program Files\SumatraPDF\SumatraPDF.exe")
LOG = pathlib.Path("print-agent.log")
logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def headers():
    return {"Authorization": f"Bearer {TOKEN}"}

def print_file(path):
    ext = path.suffix.lower()
    if ext not in {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}:
        raise RuntimeError(f"এই ফাইল টাইপের silent printing এই Agent-এ চালু নেই: {ext}. PDF বা ছবি হিসেবে দিন।")
    exe = pathlib.Path(SUMATRA)
    if not exe.is_file():
        raise RuntimeError(f"SumatraPDF পাওয়া যায়নি: {exe}. SUMATRA_PDF_EXE ঠিক করুন।")
    import subprocess
    result = subprocess.run([str(exe), "-print-to-default", "-silent", str(path)],
                            capture_output=True, text=True, timeout=180)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or f"SumatraPDF exit {result.returncode}")[:450])

def main():
    if not SERVER_URL.startswith("https://"):
        raise SystemExit("QUICKDROP_URL-এ আপনার https://...onrender.com URL দিন।")
    if not TOKEN:
        raise SystemExit("PRINT_AGENT_TOKEN environment variable সেট করুন।")
    logging.info("Print Agent started; default Windows printer will be used.")
    while True:
        try:
            response = requests.post(SERVER_URL + "/agent/claim", headers=headers(), timeout=30)
            response.raise_for_status()
            job = response.json().get("job")
            if not job:
                time.sleep(POLL_SECONDS)
                continue
            file_id = job["id"]
            try:
                download = requests.get(job["download_url"], headers=headers(), timeout=90)
                download.raise_for_status()
                suffix = pathlib.Path(job["filename"]).suffix.lower()
                with tempfile.TemporaryDirectory(prefix="molla-print-") as temp:
                    local = pathlib.Path(temp) / f"job-{file_id}{suffix}"
                    local.write_bytes(download.content)
                    print_file(local)
                requests.post(SERVER_URL + f"/agent/complete/{file_id}", headers=headers(), timeout=30).raise_for_status()
                logging.info("Print submitted successfully for job %s", file_id)
            except Exception as exc:
                logging.exception("Print failed for job %s", file_id)
                try:
                    requests.post(SERVER_URL + f"/agent/fail/{file_id}", headers=headers(),
                                  json={"error": str(exc)[:500]}, timeout=30).raise_for_status()
                except Exception:
                    logging.exception("Could not report failed job %s", file_id)
        except Exception:
            logging.exception("Agent polling/API error")
            time.sleep(max(POLL_SECONDS, 15))

if __name__ == "__main__":
    main()
