"""Run with the installed wheel and psutil on Linux."""
import http.client
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from PIL import Image


def measure(root, count):
    start = time.perf_counter()
    with subprocess.Popen(
        [sys.executable, "-m", "photoselect", "--dir", str(root), "--port", "0"],
        stdout=subprocess.PIPE, text=True, env=dict(os.environ, BROWSER="/bin/true")
    ) as server:
        try:
            port = int(re.search(r"127\.0\.0\.1:(\d+)", server.stdout.readline())[1])
            client = http.client.HTTPConnection("127.0.0.1", port, timeout=15)

            def request(path, body=None, headers=None):
                client.request("POST" if body else "GET", path, body, headers or {})
                response = client.getresponse()
                data = response.read()
                assert response.status == 200, data[:200]
                return data

            page = request("/").decode()
            startup = time.perf_counter() - start
            token = re.search(r'data-token="([^"]+)"', page)[1]
            headers = {"Content-Type": "application/json", "X-PhotoSelect": token}
            proc = psutil.Process(server.pid)
            idle = proc.memory_info().rss
            request("/preview/0")
            warm = proc.memory_info().rss
            times = []
            for index in range(count):
                start = time.perf_counter()
                body = dict(name=f"{index}.jpg", revision=index, action="skip")
                result = json.loads(request("/action", json.dumps(body), headers))
                if result["name"]:
                    request(f"/preview/{index + 1}")
                    times.append(time.perf_counter() - start)
            assert result["skipped"] == count
            growth = proc.memory_info().rss - warm
            status = Path(f"/proc/{server.pid}/status").read_text()
            peak = int(re.search(r"VmHWM:\s+(\d+)", status)[1]) * 1024
            print(count, *[round(n, 3) for n in (
                startup * 1000, idle / 2**20, peak / 2**20,
                statistics.median(times) * 1000, growth / 2**20)], flush=True)
        finally:
            server.terminate()


if __name__ == "__main__":
    print("images startup_ms idle_MiB peak_MiB median_switch_ms growth_MiB")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        Image.new("RGB", (1920, 1080), "navy").save(root / "0.jpg")
        previous = 1
        for count in (100, 1000, 10000):
            for i in range(previous, count):
                os.link(root / "0.jpg", root / f"{i}.jpg")
            measure(root, count)
            previous = count
