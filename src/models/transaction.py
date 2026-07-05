from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict


class Transaction(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    date: date
    description: str
    amount: float
    code: Optional[str] = None
    category: Optional[str] = None
    bucket: Optional[str] = None
    unknown_code: Optional[str] = None
    source: str
    loan: Optional[str] = None
    is_big_spend: bool = False
    is_family_spend: bool = False
    is_refund: bool = False
    loan_replace: bool = False
