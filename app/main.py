from app.db import create_db_and_table, engine, SessionDep

from app.schemas.Item import Item as DbItem

from fastapi.responses import PlainTextResponse
from fastapi import FastAPI, Path, Query, HTTPException, status, UploadFile, File, Response
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import Optional, Annotated

from sqlmodel import select

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up... Creating database tables")
    create_db_and_table()

    yield

    print("Shutting down...")
    engine.dispose()


fastapi_app = FastAPI(title="Item API", version="0.0.1", lifespan=lifespan)

class Item(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    quantity: int = 0

@fastapi_app.get("/", response_class=PlainTextResponse)
async def root() -> str:
    # return {"message": "Welcome to the Item API"}
    return "That is an ordinary text"


IMAGE_FIELDS = {"image_data", "image_content_type"}


@fastapi_app.get("/items", response_model_exclude=IMAGE_FIELDS)
async def list_items(
        session: SessionDep,
        limit: Annotated[int, Query(ge=1, le=100)] = 10,
        skip: Annotated[int, Query(ge=0)] =  0,
) -> list[DbItem]:
    query = select(DbItem).limit(limit=limit).offset(offset=skip)
    return list(session.exec(query).fetchall())
    

@fastapi_app.post("/items", response_model_exclude=IMAGE_FIELDS)
async def create_item(item: Item, session: SessionDep) -> DbItem:
    dbItem = DbItem(
        name=item.name,
        description=item.description,
        quantity=item.quantity,
        price=item.price
    )

    session.add(dbItem)
    session.commit()

    return dbItem

@fastapi_app.put("/items/{item_id}", response_model_exclude=IMAGE_FIELDS)
async def update_item(
        item_id: Annotated[int, Path(ge=1)],
        item: Item,
        session: SessionDep
) -> DbItem:
    dbItem = session.get(DbItem, item_id)

    if not dbItem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    dbItem.name = item.name
    dbItem.description = item.description
    dbItem.price = item.price
    dbItem.quantity = item.quantity

    session.add(dbItem)
    session.commit()

    return dbItem

@fastapi_app.delete("/items/{item_id}")
async def delete_item(
        item_id: Annotated[int, Path(ge=1)],
        session: SessionDep
) -> None:
    dbItem = session.get(DbItem, item_id)

    if not dbItem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    session.delete(dbItem)
    session.commit()


@fastapi_app.post("/items/{item_id}/image", status_code=status.HTTP_201_CREATED)
async def upload_item_image(
        item_id: Annotated[int, Path(ge=1)],
        file: Annotated[UploadFile, File(description="Image file to attach to the item")],
        session: SessionDep,
) -> dict:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File must be an image, got '{file.content_type}'",
        )

    dbItem = session.get(DbItem, item_id)
    if not dbItem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    contents = await file.read()

    dbItem.image_data = contents
    dbItem.image_content_type = file.content_type

    session.add(dbItem)
    session.commit()

    return {
        "item_id": item_id,
        "filename": file.filename,
        "content_type": file.content_type,
        "size_bytes": len(contents),
    }


@fastapi_app.get("/items/{item_id}/image")
async def get_item_image(
        item_id: Annotated[int, Path(ge=1)],
        session: SessionDep,
) -> Response:
    dbItem = session.get(DbItem, item_id)
    if not dbItem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    if not dbItem.image_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No image for this item")

    return Response(
        content=dbItem.image_data,
        media_type=dbItem.image_content_type or "application/octet-stream",
    )