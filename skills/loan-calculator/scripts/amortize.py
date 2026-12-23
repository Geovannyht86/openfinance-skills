"""Offline educational fixed-payment amortization; no personal data."""
import argparse
import json
import re
from decimal import Decimal, localcontext, ROUND_HALF_UP

def amortize(principal, annual_rate, months):
    if not all(isinstance(x,str) and re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,6})?",x) for x in (principal,annual_rate)):
        raise ValueError("Use plain decimal strings")
    p,a=Decimal(principal),Decimal(annual_rate)
    if p<=0 or a>1000 or type(months) is not int or not 1<=months<=360:
        raise ValueError("Outside supported range")
    with localcontext() as ctx:
        ctx.prec=50
        cent=Decimal("0.01")
        def rnd(x):
            return x.quantize(cent,rounding=ROUND_HALF_UP)
        if p!=rnd(p):
            raise ValueError("Principal must be in cents")
        i=(1+a/100)**(Decimal(1)/12)-1
        q=rnd(p/months if i==0 else p*i/(1-(1+i)**(-months)))
        balance=p
        rows=[]
        for month in range(1,months+1):
            interest=rnd(balance*i)
            principal_paid=balance if month==months else min(balance,max(Decimal(0),q-interest))
            balance-=principal_paid
            rows.append(dict(month=month,principal=str(principal_paid),interest=str(interest),payment=str(principal_paid+interest),balance=str(balance)))
        return rows

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("principal")
    parser.add_argument("annual_rate")
    parser.add_argument("months",type=int)
    args=parser.parse_args()
    print(json.dumps(amortize(args.principal,args.annual_rate,args.months),indent=2))
