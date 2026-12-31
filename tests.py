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


if __name__=="__main__":
    unittest.main(verbosity=2)
