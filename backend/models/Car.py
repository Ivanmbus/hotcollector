#Car model for the database
from sqlmodel import SQLModel, Field

class CarBase(SQLModel):
    model_name: str
    release_year: int | None = Field(default=None, index=True)
    series: str | None = Field(default=None, index=True)
    color: str | None = Field(default=None, index=True)
    tampo: str | None = Field(default=None, index=True)
    photo_url: str | None = Field(default=None, index=True)
    page_url: str | None = Field(default=None, index=True)
    toy_id : str | None = Field(default=None, index=True)
    series_id: str | None = Field(default=None, index=True)
    col_number: int | None = Field(default=None, index=True)



class Car(CarBase, table=True):
    id: int | None = Field(default=None, primary_key=True)

class CarPublic(CarBase):
    id: int

class CarCreate(CarBase):
    pass

class CarUpdate(CarBase):
    marca: str | None = None
    modelo: str | None = None