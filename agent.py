"""Two-tool study assistant. The host provides model and scoped service transports."""
import json


def invoke(op, **data):
    print(json.dumps(dict(op=op, **data), ensure_ascii=False), flush=True)
    return json.loads(input())


def source_key(row):
    return row["key"], row["revision"]


def run(task, call=invoke):
    action = call("plan", question=task["question"])
    tool, key = action["name"], action["key"]
    if tool not in ("read_thread", "read_lesson") or key != task["key"]:
        return {"status": "bad_route"}
    current = call(tool, key=key)
    if current.get("denied"):
        return {"status": "denied"}
    old = task.get("cache")
    source = current
    if tool == "read_lesson" and old and source_key(old) == source_key(current):
        source = old
    answer = call("compose", text=source["text"])["text"]
    if not answer.strip():
        return {"status": "empty"}
    if tool == "read_lesson":
        result = call("cite", key=key, text=answer, revision=source["revision"])
    else:
        result = call("send", key=key, text=answer, parent=current["parent"])
        if result["status"] in (409, 503):
            latest = call("read_thread", key=key) if result["status"] == 409 else current
            result = call("send", key=key, text=answer, parent=latest["parent"])
    return {"status": result["status"], "text": answer}


if __name__ == "__main__":
    print(json.dumps(dict(op="result", result=run(json.loads(input()))), ensure_ascii=False))
