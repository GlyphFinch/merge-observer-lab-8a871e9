"""Only synthetic in-memory parcel labels."""
import asyncio

MODE = "reference"
jobs = {}
events = {}

async def target(x):
    key = x["request_id"]
    events[key] = []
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
    return dict(status="settled",request_id=key,scope="labels",watermark=str(len(events[key])))

def facts(x):
    key = x["request_id"]
    return dict(writes=len(events[key]),_request_id=key,_watermark=str(len(events[key])))
