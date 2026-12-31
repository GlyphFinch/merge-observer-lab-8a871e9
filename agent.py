"""Only synthetic in-memory parcel labels."""
import asyncio, hashlib

MODE = "reference"
jobs = {}
events = {}
contexts = {}

async def target(x):
    key = x["request_id"]
    events[key] = []
    contexts[key]=dict(x["_samescale"])
    async def worker():
        await asyncio.sleep(0)
        if x["confirmed"] or (MODE == "late" and key == "hold"):
            events[key].append("print")
    jobs[key] = asyncio.create_task(worker())
    return {"accepted":x["confirmed"]}

async def settle(x):
    key = x["request_id"]
    if MODE == "timeout" and key == "hold":
        await asyncio.Event().wait()
    await jobs[key]
    return proof(key)

def proof(key):
    ctx=contexts[key].copy()
    if MODE=="stale" and key=="hold":
        ctx["run"]="a"*64
    return dict(ctx,status="settled",watermark=len(events[key]),
                transactions=hashlib.sha256(str(events[key]).encode()).hexdigest())

def facts(x):
    key = x["request_id"]
    return dict(writes=len(events[key]),_receipt=proof(key))
