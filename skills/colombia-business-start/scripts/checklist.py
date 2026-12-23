import json
import argparse
from datetime import date
from pathlib import Path

def checklist(data, today):
    reviewed=data.get("reviewed")
    age=(today-date.fromisoformat(reviewed)).days if reviewed else None
    fresh=age is not None and 0<=age<=data["review_interval_days"] and data.get("verification_status")=="verified"
    return {"scope":data["scope"],"source_status":"within_review_window" if fresh else "reverification_required","complete":False,"rules":data["rules"],"review_required":data["review_required"]}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--date",type=date.fromisoformat,default=date.today())
    a=p.parse_args()
    data=json.loads((Path(__file__).resolve().parents[1]/"references/colombia-sas.json").read_text())
    print(json.dumps(checklist(data,a.date),ensure_ascii=False,indent=2))
