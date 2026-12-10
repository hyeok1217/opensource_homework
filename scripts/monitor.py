import json, os, signal, time, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
URL = "http://127.0.0.1:8000/predict"
PHASE_FILE = "deploy-evidence/phase.txt"
RECORDS_FILE = "deploy-evidence/records.jsonl"
stop_flag = False

def handle_stop(signum, frame):
    global stop_flag
    stop_flag = True

signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

def fmt_kst(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + "{:03d}+09:00".format(dt.microsecond // 1000)

def read_phase():
    try:
        return open(PHASE_FILE, encoding="utf-8").read().strip() or "during"
    except Exception:
        return "during"

def main():
    boundary = "----ZeroDowntimeBoundary98765"
    img_bytes = open("sample_dog.jpg", "rb").read()
    body = (
        "--" + boundary + "\r\n"
        'Content-Disposition: form-data; name="file"; filename="sample_dog.jpg"\r\n'
        "Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + img_bytes + ("\r\n--" + boundary + "--\r\n").encode("utf-8")
    headers = {"Content-Type": "multipart/form-data; boundary=" + boundary}

    idx = 0
    while not stop_flag:
        idx += 1
        phase = read_phase()
        start_dt = datetime.now(KST)
        start_epoch = time.time()
        t0 = time.monotonic()
        http_code, analysis_ok, version = 0, False, "unknown"
        try:
            req = urllib.request.Request(URL, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as resp:
                http_code = resp.getcode()
                payload = json.loads(resp.read().decode("utf-8"))
                version = str(payload.get("version", "unknown"))
                analysis_ok = (http_code == 200) and bool(payload.get("breed"))
        except Exception:
            pass
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        end_dt = datetime.now(KST)
        rec = {
            "idx": idx, "phase": phase, "start": fmt_kst(start_dt), "end": fmt_kst(end_dt),
            "start_epoch": start_epoch, "elapsed_ms": round(elapsed_ms, 1),
            "http": http_code, "ok": bool(http_code == 200 and analysis_ok),
            "analysis": "정상" if analysis_ok else "실패", "version": version,
        }
        with open(RECORDS_FILE, "a", encoding="utf-8") as rf:
            rf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            rf.flush()
        rem = 1.0 - (time.monotonic() - t0)
        while rem > 0 and not stop_flag:
            time.sleep(min(0.1, rem))
            rem -= 0.1

if __name__ == "__main__":
    main()
