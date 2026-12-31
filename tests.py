from agent import solve
rows=[([True, 'pending', 3, False], 0), ([True, 'granted', 10, False], 2), ([True, 'delegated', 60, True], 12), ([False, 'granted', 8, False], 0), ([True, 'revoked', 10, True], 0), ([True, 'pending', 4, False], 0), ([True, 'granted', 9, False], 1), ([True, 'delegated', 59, True], 11)]
rows += [([True, 'pending', 8, True], 0), ([True, 'unknown', 9, True], 0), ([True, 'granted', 68, False], 8), ([True, 'delegated', 64, False], 8)]
failures = 0
for n,(args,expected) in enumerate(rows,1):
    ok = solve(*args)==expected
    print("case",n,"pass" if ok else "fail")
    failures += not ok
from itertools import product
lost = 0
for a, status, count, premium in product([True,False], ['granted','delegated','pending','revoked','unknown'], range(71), [False,True]):
    permitted = a and status not in ('revoked','pending','unknown')
    slots = range(5,61 if premium else 41,5)
    expected = sum(start <= count for start in slots) if permitted else 0
    lost += solve(a,status,count,premium) != expected
print("grid",1420,"lost",lost)
assert not failures and not lost, (failures,lost)
