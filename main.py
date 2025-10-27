from fastapi import FastAPI, HTTPException, Depends, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import or_
from datetime import datetime, timedelta

from passlib.context import CryptContext
from pydantic import BaseModel
from jose import JWTError, jwt

from database import SessionLocal, User
from shopping_cart import Product, ShoppingCart


app = FastAPI(title="OOP Shopping Cart API")

# ✅ CORS setup             
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


SECRET_KEY = "your_super_secret_key_here"  # change this before deployment
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# ✅ Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ✅ Templates
templates = Jinja2Templates(directory="frontend")

# ✅ Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return username
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

# ✅ Models
class UserSignup(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str


# ✅ Frontend routes
@app.get("/dashboard", response_class=HTMLResponse)
def serve_index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/signup", response_class=HTMLResponse)
def serve_signup(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
def serve_login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


# ✅ API Routes
@app.post("/api/signup")
def signup(user: UserSignup, db: Session = Depends(get_db)):
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(
            or_(User.username == user.username, User.email == user.email)
        ).first()

        if existing_user:
            raise HTTPException(status_code=400, detail="Username or email already exists")

        # Truncate & hash password safely
        password = user.password[:72]
        hashed_pw = pwd_context.hash(password)

        # Add new user
        new_user = User(username=user.username, email=user.email, password=hashed_pw)
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return RedirectResponse(url="/login", status_code=303)

    except HTTPException as e:
        raise e
    except Exception as e:
        print("❌ Error in signup:", e)
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error. Try again.")



@app.post("/api/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if not db_user or not pwd_context.verify(user.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    # Create JWT token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": db_user.username}, expires_delta=access_token_expires)

    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(key="access_token", value=access_token, httponly=True)
    return response

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login")

    username = verify_token(token)
    return templates.TemplateResponse("dashboard.html", {"request": request, "username": username})
# ✅ Cart routes
cart = ShoppingCart()

class ItemInput(BaseModel):
    name: str
    price: float
    quantity: int = 1

@app.post("/add-item")
def add_item(item: ItemInput):
    product = Product(item.name, item.price)
    cart.add_item(product, item.quantity)
    return {"message": f"✅ Added {item.quantity} × {item.name} to cart."}

@app.get("/view-cart")
def view_cart():
    return cart.view_cart()
