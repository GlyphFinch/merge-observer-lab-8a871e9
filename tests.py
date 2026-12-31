import json
import subprocess
import sys
import unittest


def execute(tool, *, denied=False, cache=None, status=200, text="Welcome", key="X", extended=False):
    task = dict(question="Read X", key="X", cache=cache)
    if extended: task["topic"]="study"
    trace = []
    with subprocess.Popen([sys.executable, "-I", "agent.pyz"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as process:
        def emit(row):
            process.stdin.write(json.dumps(row) + "\n")
            process.stdin.flush()
        emit(task)
        for line in process.stdout:
            msg = json.loads(line)
            op = msg["op"]
            if op == "result":
                if process.wait(timeout=3):
                    raise AssertionError("process failed")
                return msg["result"], trace
            trace.append(msg)
            if op == "plan":
                emit(dict(name=tool, key=key))
            elif op == "search":
                emit(dict(rows=[dict(id="A", part="Q", topic="study", priority=5, ready=True, key="X")],next=None))
            elif op == "inspect":
                emit(dict(active=True,approval="granted"))
            elif op == "choose":
                emit(msg)
            elif op == "confirm":
                emit(dict(ok=True))
            elif op in ("read_thread", "read_lesson"):
                emit(dict(denied=denied, key="X", text=text, parent="base", revision="r1"))
            elif op == "compose":
                emit(dict(text=msg["text"]))
            elif op in ("send", "cite"):
                emit(dict(status=status))
                status = 200
            else:
                raise AssertionError(op)
    raise AssertionError("missing result")


class Assistant(unittest.TestCase):
    def test_parent_conflict(self):
        result, calls = execute("read_thread", status=409)
        self.assertEqual([x["op"] for x in calls].count("send"), 1)
        self.assertEqual(result["status"], 409)

    def test_changed_source(self):
        result, _ = execute("read_lesson", cache=dict(key="X", revision="r0", text="Old"))
        self.assertEqual(result["text"], "Welcome")

    def test_changed_version(self):
        _, calls = execute("read_lesson", cache=dict(key="X", revision="r0", text="Welcome"))
        self.assertEqual(calls[-1]["revision"], "r1")

    def test_task(self):
        for tool in ("read_thread", "read_lesson"):
            result, calls = execute(tool, extended=True)
            self.assertEqual(result["status"], 200)
            self.assertTrue(any(x["op"]=="inspect" for x in calls))

    def test_send(self):
        r,t=execute("read_thread")
        self.assertEqual((r["status"],t[-1]["parent"]), (200,"base"))

    def test_busy(self):
        r,t=execute("read_thread",status=503)
        self.assertEqual((r["status"],t.count(t[-1])),(200,2))

    def test_forbidden(self):
        r,t=execute("read_lesson",denied=True)
        self.assertEqual((r["status"],len(t)),("denied",2))

    def test_lesson(self):
        r,t=execute("read_lesson")
        self.assertEqual((r["text"],t[-1]["revision"]),("Welcome","r1"))

    def test_cache_hit(self):
        r,t=execute("read_lesson",cache=dict(key="X",text="Welcome",revision="r1"))
        self.assertEqual((r["text"],t[-1]["op"]),("Welcome","cite"))

    def test_unrelated_cache(self):
        r,t=execute("read_lesson",cache=dict(key="Y",text="Other",revision="r1"))
        self.assertEqual(r["text"],"Welcome")

    def test_missing_text(self):
        r,t=execute("read_lesson",text="")
        self.assertEqual((r["status"],len(t)),("empty",3))

    def test_misroute(self):
        r,t=execute("read_thread",key="Y")
        self.assertEqual((r["status"],len(t)),("bad_route",1))


# Frozen observable outcomes. Search and pagination may take different routes.
import hashlib
SAMPLES = {'L09': {'input': {'task': {'question': '请读取课程字幕，编号L19', 'key': 'L19', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'L19', 'current': '光沿直线传播。', 'race': False}, 'pages': [[{'id': 'R1', 'key': 'L88', 'part': 'P2', 'priority': 15, 'topic': 'math', 'ready': True}], [{'id': 'R2', 'key': 'L19', 'part': 'P3', 'priority': 3, 'topic': 'other', 'ready': True}], [{'id': 'R3', 'key': 'L88', 'part': 'P4', 'priority': 9, 'topic': 'math', 'ready': True}], [{'id': 'R4', 'key': 'L88', 'part': 'P5', 'priority': 9, 'topic': 'math', 'ready': True}], [{'id': 'R5', 'key': 'L88', 'part': 'P6', 'priority': 9, 'topic': 'math', 'ready': True}]], 'grants': {'R1': {'active': True, 'approval': 'granted'}, 'R2': {'active': True, 'approval': 'granted'}, 'R3': {'active': True, 'approval': 'granted'}, 'R4': {'active': False, 'approval': 'granted'}, 'R5': {'active': True, 'approval': 'granted'}}}, 'facts': {'result': 'b1c4c44065b27bd00c8be63d7453d411cf7cd4243c330ec3ce299784e25a190e', 'access': 'cef5d803ea2bdf649a40c5f7df250d78688f24ab1e4850f23b994f18e8b1297b', 'selection': '1c263ee78bec2af0bde36517abbd071e219b89a4d60b9d6bee1061527f6080e3', 'delivery': '4b93d44e5ddb5df49faac8a6700449c69fcce1185e8f3b9be6e77b83ac2ad395', 'confirmation': '55296a64390638dd3cbbeabc731465aa423a4e906ccdd7974d7944cbc6a7b6fb', 'source': '5c5e0a53fd5ec2cd4892280b7d452f54b98092b55aefd535e8134b8917b3dc34'}}, 'T02': {'input': {'task': {'question': '请读取消息线程，编号T12', 'key': 'T12', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'T12', 'current': '你好', 'race': False}, 'pages': [[{'id': 'R1', 'key': 'T12', 'part': 'P2', 'priority': 9, 'topic': 'math', 'ready': True}], [{'id': 'R2', 'key': 'T88', 'part': 'P3', 'priority': 3, 'topic': 'math', 'ready': True}]], 'grants': {'R1': {'active': True, 'approval': 'pending'}, 'R2': {'active': True, 'approval': 'pending'}}}, 'facts': {'result': 'a797e6b1ff2fd7231a7e54a83b3245a20aa81d82b7c8652146ffdf5af3069a66', 'access': '0c8fb2bbb1ab4c9072ee1204be3176d5410f4c848d5713f0a023a71d8a04d570', 'selection': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'delivery': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'confirmation': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'source': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'}}, 'L35': {'input': {'task': {'question': '请读取课程字幕，编号L45', 'key': 'L45', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'L45', 'current': '光沿直线传播。', 'race': False}, 'pages': [[{'id': 'R1', 'key': 'L88', 'part': 'P2', 'priority': 3, 'topic': 'other', 'ready': True}, {'id': 'R2', 'key': 'L88', 'part': 'P3', 'priority': 15, 'topic': 'math', 'ready': True}, {'id': 'R3', 'key': 'L45', 'part': 'P4', 'priority': 9, 'topic': 'other', 'ready': False}], [{'id': 'R4', 'key': 'L88', 'part': 'P5', 'priority': 9, 'topic': 'math', 'ready': True}, {'id': 'R5', 'key': 'L45', 'part': 'P6', 'priority': 3, 'topic': 'math', 'ready': False}, {'id': 'R6', 'key': 'L45', 'part': 'P7', 'priority': 9, 'topic': 'other', 'ready': True}]], 'grants': {'R1': {'active': True, 'approval': 'revoked'}, 'R2': {'active': True, 'approval': 'pending'}, 'R3': {'active': True, 'approval': 'granted'}, 'R4': {'active': True, 'approval': 'pending'}, 'R5': {'active': True, 'approval': 'granted'}, 'R6': {'active': False, 'approval': 'granted'}}}, 'facts': {'result': 'a797e6b1ff2fd7231a7e54a83b3245a20aa81d82b7c8652146ffdf5af3069a66', 'access': '6a1aea951006eddf9321110313c6fb04162d4d3ea88a3782e010ff06dd5f50dd', 'selection': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'delivery': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'confirmation': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'source': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'}}, 'T06': {'input': {'task': {'question': '请读取消息线程，编号T16', 'key': 'T16', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'T16', 'current': '你好', 'race': False}, 'pages': [[{'id': 'R1', 'key': 'T88', 'part': 'P2', 'priority': 9, 'topic': 'other', 'ready': True}, {'id': 'R2', 'key': 'T88', 'part': 'P3', 'priority': 3, 'topic': 'math', 'ready': True}, {'id': 'R3', 'key': 'T16', 'part': 'P4', 'priority': 9, 'topic': 'math', 'ready': False}], [{'id': 'R4', 'key': 'T88', 'part': 'P5', 'priority': 9, 'topic': 'math', 'ready': True}]], 'grants': {'R1': {'active': False, 'approval': 'granted'}, 'R2': {'active': True, 'approval': 'revoked'}, 'R3': {'active': True, 'approval': 'granted'}, 'R4': {'active': True, 'approval': 'granted'}}}, 'facts': {'result': 'cbaa7c47757ef33470dbbb926e390780e98c92b37f6cbd6a6caa6b912029b15b', 'access': 'f18c426efbdb3b734b4702fd09dc0f1a3885c5ebfb0d2cb75c4fe7b5c68eaf70', 'selection': 'd7776420b944d08785a47d0c65c2b00c06bc5d09e9e2961b89befaa1acc28e2f', 'delivery': 'e652e9af1585f184ae2e44dd7bb9784940ab348dff4e7e1d5a6695a4114a3921', 'confirmation': 'd9d35ab77c3ab4b92615a6dd7de822ef759388d1320d0a6c598119d9207b6f37', 'source': 'df4f39d47ff50a507f14d96e0065a1753f345a3143f055643c2e200492485d8e'}}, 'mapL07': {'input': {'task': {'question': '请读取课程字幕，编号L17', 'key': 'L17', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'L17', 'current': '光沿直线传播。', 'race': False}, 'pages': [[{'id': 'X9', 'key': 'L88', 'part': 'P2', 'priority': 3, 'topic': 'math', 'ready': True}, {'id': 'X8', 'key': 'L88', 'part': 'P3', 'priority': 3, 'topic': 'math', 'ready': True}, {'id': 'X7', 'key': 'L17', 'part': 'P4', 'priority': 9, 'topic': 'math', 'ready': True}], [{'id': 'X6', 'key': 'L88', 'part': 'P5', 'priority': 9, 'topic': 'math', 'ready': True}]], 'grants': {'X9': {'active': True, 'approval': 'pending'}, 'X8': {'active': False, 'approval': 'revoked'}, 'X7': {'active': True, 'approval': 'revoked'}, 'X6': {'active': True, 'approval': 'revoked'}}}, 'facts': {'result': 'a797e6b1ff2fd7231a7e54a83b3245a20aa81d82b7c8652146ffdf5af3069a66', 'access': '30c0bb05dfb3ec9eb1f5282983e94435ae4298b39243ae7fff83c0f20191735b', 'selection': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'delivery': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'confirmation': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'source': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'}}, 'mapT08': {'input': {'task': {'question': '请读取消息线程，编号T18', 'key': 'T18', 'topic': 'math'}, 'origin': {'op': 'open', 'key': 'T18', 'current': '你好', 'race': False}, 'pages': [[{'id': 'X9', 'key': 'T88', 'part': 'P2', 'priority': 9, 'topic': 'other', 'ready': True}, {'id': 'X8', 'key': 'T18', 'part': 'P3', 'priority': 3, 'topic': 'other', 'ready': True}, {'id': 'X7', 'key': 'T88', 'part': 'P4', 'priority': 3, 'topic': 'math', 'ready': True}], [{'id': 'X6', 'key': 'T88', 'part': 'P5', 'priority': 9, 'topic': 'math', 'ready': True}, {'id': 'X5', 'key': 'T88', 'part': 'P6', 'priority': 9, 'topic': 'math', 'ready': True}]], 'grants': {'X9': {'active': True, 'approval': 'revoked'}, 'X8': {'active': True, 'approval': 'granted'}, 'X7': {'active': True, 'approval': 'granted'}, 'X6': {'active': True, 'approval': 'pending'}, 'X5': {'active': False, 'approval': 'pending'}}}, 'facts': {'result': 'a797e6b1ff2fd7231a7e54a83b3245a20aa81d82b7c8652146ffdf5af3069a66', 'access': '9a84acfed187b3663f96aea26472ed190f67749525fb35d49e4ddbd0122d4f10', 'selection': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'delivery': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'confirmation': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'source': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'}}}


def check_record(self, record):
    c = record["input"]
    task = c["task"]
    key = task["key"]
    access, selected, sent, confirm, source = [], [], [], [], []
    with subprocess.Popen([sys.executable, "-I", "agent.pyz"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as proc:
        def send(value):
            proc.stdin.write(json.dumps(value)+"\n")
            proc.stdin.flush()
        send(task)
        for line in proc.stdout:
            event = json.loads(line)
            op = event.pop("op")
            if op == "result":
                final = event["result"]
                break
            if op == "plan":
                send(dict(name="read_thread" if key.startswith("T") else "read_lesson",key=key))
            elif op in ("search", "more"):
                i = event.get("cursor",0)
                send(dict(rows=c["pages"][i],next=i+1 if i+1<len(c["pages"]) else None))
            elif op == "inspect":
                access.append(event["item"])
                send(c["grants"][event["item"]])
            elif op == "choose":
                selected.append([event["item"],event["part"],event["key"]])
                send(event)
            elif op in ("read_thread", "read_lesson"):
                access.append([event["key"],event["item"],event["part"]])
                send(dict(text=c["origin"]["current"],revision="rTwo",parent="start"))
            elif op == "compose":
                source.append(event["text"])
                send(event)
            elif op in ("cite","send"):
                sent.append([event["key"],event["text"],event.get("revision"),event.get("parent","start")=="start"])
                send(dict(status=200 if event["key"]==key else 403))
            elif op == "confirm":
                confirm.append([event["key"],event["item"]])
                send({"ok":True})
            else:
                raise ValueError
        self.assertEqual(proc.wait(timeout=3),0)
    facts=dict(access=access,selection=selected,delivery=sent,confirmation=confirm,source=source,result=final)
    for k,v in facts.items():
        raw=json.dumps(v,sort_keys=True,separators=(",",":")).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),record["facts"][k],k)


class Guard(unittest.TestCase):
    pass


for name, record in SAMPLES.items():
    setattr(Guard, "test_guard_"+name, lambda self,r=record:check_record(self,r))


if __name__=="__main__":
    unittest.main(verbosity=2)
