import json
from backend.models.Car import CarCreate


def parse_cars(ruta_archivo: str):
    cars = []
    with open(ruta_archivo, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)

            # Compruebo que los datos que son obligatorios estén en el diccionario
            required_fields = ["model_name", "release_year", "series", "color", "tampo", "photo_url",
                               "page_url", "toy_#", "series_#", "col_#"]
            for field in required_fields:
                if repr(data[field]) == "''" or repr(data[field]) == "None":
                    data[field] = None
                if (field == "release_year" or field == "col_#") and data[field] is not None:
                    try:
                        data[field] = int(data[field])
                    except (ValueError, TypeError):
                        data[field] = None

            car = CarCreate(
                model_name=data["model_name"],
                release_year=data["release_year"],
                series=data["series"],
                color=data["color"],
                tampo=data.get("tampo"),
                photo_url=data.get("photo_url"),
                page_url=data.get("page_url"),
                toy_id=data.get("toy_id"),
                series_id=data.get("series_id"),
                col_number=data.get("col_number"),
            )
            cars.append(car)
    return cars



            
            