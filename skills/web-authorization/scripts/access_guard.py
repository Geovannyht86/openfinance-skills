"""Compare observed authorization decisions against an explicit policy matrix."""
def check(policy, observations):
    issues=[]
    seen=set()
    for row in observations:
        key=(row["role"],row["action"],row["resource"])
        seen.add(key)
        expected=policy.get(key,False)
        if type(row["allowed"]) is not bool or row["allowed"] is not expected:
            issues.append({"case":key,"issue":"decision mismatch"})
    for key in policy.keys()-seen:
        issues.append({"case":key,"issue":"missing observation"})
    return issues
