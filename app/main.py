from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Expense

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="SpendWise", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def dashboard(request: Request, db: Session = Depends(get_db)):
    expenses = db.scalars(select(Expense).order_by(Expense.spent_on.desc(), Expense.id.desc())).all()
    total = db.scalar(select(func.coalesce(func.sum(Expense.amount), 0))) or Decimal("0")
    categories = db.execute(
        select(Expense.category, func.sum(Expense.amount))
        .group_by(Expense.category).order_by(func.sum(Expense.amount).desc())
    ).all()
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "expenses": expenses, "total": total, "categories": categories,
         "today": date.today().isoformat()},
    )

@app.post("/expenses")
def add_expense(
    title: str = Form(...),
    category: str = Form(...),
    amount: str = Form(...),
    spent_on: date = Form(...),
    notes: str = Form(""),
    db: Session = Depends(get_db),
):
    title = title.strip()
    category = category.strip()
    notes = notes.strip()
    if not title or len(title) > 100 or not category or len(category) > 40 or len(notes) > 300:
        raise HTTPException(status_code=400, detail="Please check the text field lengths.")
    try:
        value = Decimal(amount)
    except InvalidOperation:
        raise HTTPException(status_code=400, detail="Amount must be a valid number.")
    if not value.is_finite() or value <= 0 or value > Decimal("99999999.99"):
        raise HTTPException(status_code=400, detail="Amount must be greater than zero and within the allowed limit.")
    db.add(Expense(title=title, category=category, amount=value, spent_on=spent_on, notes=notes))
    db.commit()
    return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/expenses/{expense_id}/delete")
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    db.delete(expense)
    db.commit()
    return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
