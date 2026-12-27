from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlmodel import Field, Session, SQLModel, create_engine, select
from backend.models.Car import Car, CarPublic
from db.seed import parse_cars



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
def create_car(car: Car, session: SessionDep):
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

