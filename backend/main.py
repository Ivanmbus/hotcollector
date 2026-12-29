from datetime import UTC, datetime, timedelta
import os
from typing import Annotated
import jwt
from jwt.exceptions import InvalidTokenError
from fastapi import Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel
from sqlmodel import Field, Session, SQLModel, create_engine, select
from backend.models.Car import Car, CarCreate, CarPublic
from backend.models.User import User, UserCreate, UserLogin, UserPublic
from db.seed import parse_cars
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from dotenv import load_dotenv


load_dotenv.load_dotenv()  # Carga las variables de entorno desde el archivo .env

sqlite_file_name = "database.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

#Desactiva la comprobación de hilos para permitir el acceso desde múltiples hilos ya que fastapi puede manejar múltiples solicitudes simultáneamente 
# y SQLite tiene restricciones de acceso a la base de datos desde múltiples hilos. 
connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, echo=True, connect_args=connect_args)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

#Asegura que la sesión se cierra correctamente después de su uso
# Se usuará para que solo haya una sesión por endpoint y se cierre automáticamente después de que la solicitud se complete.
def get_session():
    with Session(engine) as session:
        yield session

SessionDep = Annotated[Session, Depends(get_session)]

#El parámetro lifespan se utiliza para que create_db_and_tables se ejecute una sola vez al iniciar la aplicación y no en cada solicitud.
app = FastAPI(dependencies =[Depends(create_db_and_tables, scope = "lifespan")])
#El parámetro tokenUrl contiene la url que el cliente debe usar para enviar el usuario y la contraseña para obtener el token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

########################################################################################
#LOGIN AND AUTHENTICATION

SECRET_KEY = os.environ["SECRET_KEY"]  # Obtén la clave secreta desde las variables de entorno, con un valor predeterminado
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: str| None = None


password_hash = PasswordHash.recommended()

DUMMY_HASH = password_hash.hash("dummy_password")


def verify_password(plain_password, hashed_password):
    return password_hash.verify(plain_password, hashed_password)

def get_password_hash(password):
    return password_hash.hash(password)



def get_user( username: str, session: SessionDep):
    user = session.exec(select(User).where(User.username == username)).first()
    return user

def authenticate_user( username: str, password: str, session: SessionDep):
    user = get_user(username, session)
    if not user:
        verify_password(password, DUMMY_HASH)
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=15)
    to_encode.update({"exp":expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt




async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], session: SessionDep):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except jwt.PyJWTError:
        raise credentials_exception
    user = get_user(username=token_data.username, session=session)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


@app.post("/token")
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep
) -> Token:
    user = authenticate_user(form_data.username, form_data.password, session)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return Token(access_token=access_token, token_type="bearer")


@app.get("/users/me", response_model=UserPublic)
async def read_users_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    return current_user


#########################################################################################

#USER ENDPOINTS

@app.post("/users/", response_model=UserPublic)
def create_user(user: UserCreate, session: SessionDep):
    #Compruebo si el nombre de usuario ya existe en la base de datos
    existing_user = session.exec(select(User).where(User.username == user.username)).first()
    if existing_user:
        raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail="Username already registered")

    #Compruebo si el correo electrónico ya existe en la base de datos
    existing_email = session.exec(select(User).where(User.email == user.email)).first()
    if existing_email:
        raise HTTPException(status_code = status.HTTP_409_CONFLICT, detail="Email already registered")

    #Creo el hash a partir de la contraseña
    password_hash = get_password_hash(user.password)

    db_user = User.model_validate(user, update={"hashed_password": password_hash})
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


#CAR ENPOINTS

@app.post("/seed_cars/", response_model=CarPublic)
def seed_database( session: SessionDep):
    ruta_archivo = "db/hotwheels_db_v6.jsonl"
    cars = parse_cars(ruta_archivo)
    db_cars = [Car.model_validate(car) for car in cars]
    session.add_all(db_cars)
    session.commit()
    for db_car in db_cars:
        session.refresh(db_car)
    return db_cars

@app.post("/cars/", response_model=CarPublic)
def create_car(token: Annotated[str, Depends(oauth2_scheme)], car: CarCreate, session: SessionDep):
    db_car = Car.model_validate(car)
    session.add(db_car)
    session.commit()
    session.refresh(db_car)
    return db_car

# Endpoint para leer todos los coches con paginación. Se puede especificar un offset y un límite para controlar la cantidad de resultados devueltos.
@app.get("/cars/")
def read_cars(session: SessionDep,offset: int = 0,limit: Annotated[int, Query(le=10)] = 10,) -> list[Car]:
    cars = session.exec(select(Car).offset(offset).limit(limit)).all()
    return cars

@app.delete("/cars/{car_id}")
def delete_car(car_id: int, session: SessionDep):
    car = session.get(Car, car_id)
    if not car:
        raise HTTPException(status_code=404, detail="Car not found")
    session.delete(car)
    session.commit()
    return {"ok": True}

