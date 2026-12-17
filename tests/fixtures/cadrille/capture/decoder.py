"""Record local decoder requests and return benign, configured replies."""

import base64
import hashlib
import json
import os
import signal
import subprocess
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]
    assert args[:4] == ["run", "--locked", "--offline", "--project"]
    assert Path(args[6]).name == "worker.py"
    assets = Path(args[args.index("--assets") + 1])
    frozen = Path(os.environ["CADRILLE_TEST_FROZEN"])
    config = json.loads((assets / "replies.json").read_bytes())

    def record(event):
        with (assets / "requests.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(event) + "\n")

    if "--verify" in args:
        record({"action": "verify"})
        return
    checkpoint = args[args.index("--checkpoint") + 1]
    record({"action": "start", "checkpoint": checkpoint})
    sys.stdout.write("ready\n")
    sys.stdout.flush()
    cloud_manifest = json.loads((frozen / "clouds/manifest.json").read_bytes())
    stems = {
        row["sample"]["artifact"]["sha256"]: row["stem"]
        for row in cloud_manifest["rows"]
        if row["sample"] is not None
    }
    for line in sys.stdin.buffer:
        payload = base64.b64decode(line.rstrip(b"\n"), validate=True)
        assert len(payload) == 3072
        digest = hashlib.sha256(payload).hexdigest()
        stem = stems[digest]
        row_path = frozen / "predictions" / checkpoint / f"{stem}.json"
        reservation = json.loads(row_path.read_bytes())
        assert reservation["status"] == "reserved"
        assert reservation["attempts"] == 1
        assert reservation["cloud_sha256"] == digest
        event = {"action": "dispatch", "checkpoint": checkpoint, "stem": stem, "cloud": digest}
        reply = config.get(f"{checkpoint}/{stem}", {"text": "# café\r\nr = None\n"})
        if reply.get("hold"):
            child = subprocess.Popen([sys.executable, "-c", "import signal; signal.pause()"])
            event.update(parent=os.getpid(), child=child.pid)
            record(event)
            signal.pause()
        record(event)
        if reply.get("exit"):
            return
        if "text" in reply:
            reason = reply.get("finish_reason", "stop")
            reply = {
                "raw": base64.b64encode(reply["text"].encode()).decode(),
                "token_count": 768 if reason == "length" else 4,
                "finish_reason": reason,
            }
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
