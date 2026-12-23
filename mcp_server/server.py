"""Local read-only financial tools; no network or filesystem input."""
from pathlib import Path
import sys
from decimal import Decimal
from mcp.server import MCPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "loan-calculator" / "scripts"))
from amortize import amortize

mcp = MCPServer("OpenFinance")

@mcp.tool()
def loan_schedule(principal: str, annual_rate: str, months: int) -> list[dict]:
    """Educational monthly amortization, effective annual percentage, no fees."""
    return amortize(principal, annual_rate, months)

@mcp.tool()
def loan_summary(principal: str, annual_rate: str, months: int) -> dict:
    """Summarize educational loan cash flows, excluding fees and insurance."""
    rows = amortize(principal, annual_rate, months)
    return {"months": months, "total_payment": str(sum(Decimal(row["payment"]) for row in rows)), "total_interest": str(sum(Decimal(row["interest"]) for row in rows)), "final_balance": rows[-1]["balance"]}

if __name__ == "__main__":
    mcp.run()
