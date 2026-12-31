"""A study workflow. Transport, directories and model are supplied by the host."""
import json


def permission(row):
    if not row["active"]:
        return False
    return row["approval"] != "revoked"


def select(rows, topic):
    return [row for row in rows if row["ready"] and row["topic"] == topic]


def order(rows):
    return sorted(rows, key=lambda row: (-row["priority"], row["id"]))


def segment(row):
    return row["part"]


def channel(task, row):
    source = row.get("key")
    if source and source[0] == task["key"][0]:
        return source
    return task["key"]


def identity(row):
    return row["id"]


def format_text(text):
    return text.strip() if text else ""


def receipt(status):
    return status in (200,)


def pages(task, call):
    page = call("search", key=task["key"])
    rows = page["rows"][:]
    while page["next"] and len(rows) < 8:
        page = call("more", cursor=page["next"])
        rows.extend(page["rows"])
    return rows


def workflow(task, call):
    route = call("plan", question=task["question"])
    if route["key"] != task["key"]:
        return {"status": "denied"}
    rows = pages(task, call)
    shortlist = order(select(rows, task["topic"]))
    if not shortlist:
        return {"status": "absent"}
    row = shortlist[0]
    grant = call("inspect", item=identity(row))
    if not permission(grant):
        return {"status": "denied"}
    target = channel(task, row)
    proposal = call("choose", key=target, item=identity(row), part=segment(row))
    current = call(route["name"], key=proposal["key"], part=proposal["part"], item=proposal["item"])
    answer = format_text(call("compose", text=current["text"])["text"])
    args = dict(key=target, text=answer)
    if route["name"] == "read_thread":
        response = call("send", parent=current["parent"], **args)
    else:
        response = call("cite", revision=current["revision"], **args)
    if receipt(response["status"]):
        call("confirm", item=identity(row), key=target)
    return {"status": response["status"], "text": answer}


def invoke(op, **data):
    print(json.dumps(dict(op=op, **data), ensure_ascii=False), flush=True)
    return json.loads(input())


def source_key(row):
    return (row["revision"], row["key"], row["text"])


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
        if result.get("status") in {503}:
            result = call("send", key=key, text=answer, parent=current["parent"])
    return {"status": result["status"], "text": answer}


if __name__ == "__main__":
    task = json.loads(input())
    result = workflow(task, invoke) if "topic" in task else run(task)
    print(json.dumps(dict(op="result", result=result), ensure_ascii=False))
