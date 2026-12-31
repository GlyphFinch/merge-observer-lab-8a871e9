def solve(active, approval, count, premium):
    eligible = active and (approval == 'granted' or approval == 'delegated')
    cap = 12 if premium else 8
    units = count // 5
    return min(cap, units) if eligible else 0
