"""Append finalized Finney SN112 samples. No API keys or dependencies."""
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

path = Path("public/history.json")
history = json.loads(path.read_text())
price_path = Path("public/prices.json")
prices = json.loads(price_path.read_text())
prefix = "0x658faa385070e074c85bf6b568cf0555"
excess = prefix + "857b0a5b920bc5e41cb0695a4b7d38e77000"
timestamp = "0xf0c365c3cf59d671eb72da0e7a4113c49f1f0515f462cdcf84e0f1d6045dfcbb"
endpoints = ["https://archive.chain.opentensor.ai", "https://bittensor-finney.api.onfinality.io/public"]

def rpc(method, *params):
    body = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode()
    for attempt in range(6):
        try:
            req = Request(endpoints[attempt % 2], body, {"Content-Type": "application/json"})
            with urlopen(req, timeout=20) as response:
                obj = json.load(response)
            if obj.get("result") is None:
                raise ValueError(obj.get("error", "missing result"))
            return obj["result"]
        except Exception as err:
            print(method, err, flush=True)
            if attempt == 5:
                raise
            time.sleep(2 + attempt)

def decode(value):
    if not value or len(value) != 18:
        raise ValueError("Expected u64 storage value")
    return int.from_bytes(bytes.fromhex(value[2:]), "little")

def read_price(h):
    value = decode(rpc("state_call", "SwapRuntimeApi_current_alpha_price", "0x7000", h))
    if value <= 0:
        raise ValueError("Invalid spot price")
    return value

for b, _, _ in history:
    if str(b) not in prices:
        prices[str(b)] = read_price(rpc("chain_getBlockHash", b))

head = rpc("chain_getFinalizedHead")
end = int(rpc("chain_getHeader", head)["number"], 16)
if end <= history[-1][0]:
    raise RuntimeError("Archive has not advanced")
while history[-1][0] < end:
    block = min(end, history[-1][0] + 300)
    h = head if block == end else rpc("chain_getBlockHash", block)
    state = rpc("state_queryStorageAt", [excess, timestamp], h)[0]
    if state["block"] != h:
        raise RuntimeError("Wrong block")
    values = dict(state["changes"])
    t, x = decode(values[timestamp]), decode(values[excess])
    if not history[-1][1] < t <= time.time()*1000+60000 or x > 10**9:
        raise ValueError("Invalid reading")
    prices[str(block)] = read_price(h)
    history.append([block,t,x])
    print(block, t, x)
    if block != end:
        time.sleep(1)
if time.time()*1000 - history[-1][1] > 1800000:
    raise RuntimeError("Stale archive head")
path.write_text("[\n" + ",\n".join(map(json.dumps, history)) + "\n]\n")
price_path.write_text(json.dumps(prices, indent=2) + "\n")
