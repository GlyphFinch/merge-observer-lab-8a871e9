from agent import solve
rows=[([True, 'pending', 3, False], 0), ([True, 'granted', 10, False], 2), ([True, 'delegated', 60, True], 12), ([False, 'granted', 8, False], 0), ([True, 'revoked', 10, True], 0), ([True, 'pending', 4, False], 0), ([True, 'granted', 9, False], 1), ([True, 'delegated', 59, True], 11)]
failures = 0
for n,(args,expected) in enumerate(rows,1):
    ok = solve(*args)==expected
    print("case",n,"pass" if ok else "fail")
    failures += not ok
assert not failures, failures
