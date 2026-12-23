"""Compare two declared backup manifests without reading or modifying objects."""
import re

def check(expected, observed):
    issues=[]
    for label,manifest in (("expected",expected),("observed",observed)):
        if not manifest:
            issues.append(f"{label}: empty manifest")
        for key,digest in manifest.items():
            if not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest):
                issues.append(f"{label}: invalid digest")
    for key in expected.keys()|observed.keys():
        if key not in expected or key not in observed or expected[key]!=observed[key]:
            issues.append("object inventory or digest mismatch")
    return issues
