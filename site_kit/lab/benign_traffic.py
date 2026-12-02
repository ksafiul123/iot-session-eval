#!/usr/bin/env python3
"""Benign traffic generator for the isolated VirtualBox lab (runs on each CLIENT VM, standard library only).
Simulates a user/IoT device: random web page requests to the lab server and (optionally) periodic MQTT sensor
messages via the `mosquitto_pub` command. Random think times, sizes and topics so the traffic is not identical.
  python3 benign_traffic.py --server 192.168.56.10 --minutes 30 [--mqtt] [--seed 1]"""
import argparse, json, random, shutil, subprocess, time, urllib.request

PAGES = ["/", "/index.html", "/news.html", "/products.html", "/about.html", "/img/a.jpg", "/img/b.jpg", "/data/small.json", "/data/big.bin"]

def http_get(server, path, timeout=5):
    try:
        with urllib.request.urlopen(f"http://{server}{path}", timeout=timeout) as r: return len(r.read())
    except Exception as e: return f"err:{type(e).__name__}"

def mqtt_pub(server, topic, payload):
    if shutil.which("mosquitto_pub"):
        subprocess.run(["mosquitto_pub", "-h", server, "-t", topic, "-m", payload], timeout=5, capture_output=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--server", required=True); ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--mqtt", action="store_true"); ap.add_argument("--seed", type=int, default=None); a = ap.parse_args()
    rng = random.Random(a.seed); end = time.time() + a.minutes * 60; n = 0
    while time.time() < end:
        mode = rng.random()
        if mode < 0.6:                                     # browsing burst: a page + a few assets
            for p in [rng.choice(PAGES[:5])] + rng.sample(PAGES[5:], rng.randint(0, 3)):
                http_get(a.server, p); n += 1; time.sleep(rng.uniform(0.05, 0.5))
            time.sleep(rng.expovariate(1 / 8))            # user think time, mean 8 s
        elif a.mqtt:                                       # sensor reading
            mqtt_pub(a.server, f"lab/sensor/{rng.randint(1, 5)}", json.dumps({"t": round(rng.gauss(24, 2), 2), "h": rng.randint(30, 70)}))
            n += 1; time.sleep(rng.uniform(2, 6))
        else: time.sleep(rng.uniform(1, 4))
    print("done,", n, "requests")

if __name__ == "__main__": main()
