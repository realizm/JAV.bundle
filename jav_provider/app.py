from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from .service import (
    ProviderService,
    decode_rating_key,
    encode_rating_key,
)


service = ProviderService()
PROVIDER_ID = "tv.plex.agents.custom.realizm.javbundle"

app = FastAPI(title="JAV Metadata Provider")


@app.get("/")
def provider_info():
    return {
        "MediaProvider": {
            "identifier": PROVIDER_ID,
            "title": "JAV Metadata Provider",
            "version": "1.0.0",
            "Types": [
                {
                    "type": 1,
                    "Scheme": [{"scheme": PROVIDER_ID}],
                }
            ],
            "Feature": [
                {"type": "metadata", "key": "/metadata"},
                {"type": "match", "key": "/match"},
            ],
        }
    }


@app.post("/match")
def match(payload: Optional[dict] = None,
          name: str = Query(default=""),
          filename: str = Query(default=""),
          directory: str = Query(default=""),
          lang: str = Query(default="ja"),
          plex_language: Optional[str] = Header(
              default=None, alias="X-Plex-Language")):
    payload = payload or {}
    name = payload.get("name") or payload.get("title") or name
    filename = payload.get("filename") or payload.get("file") or filename
    directory = payload.get("directory") or directory
    lang = payload.get("lang") or plex_language or lang
    matches = service.match(name, filename, directory, lang)
    if not payload.get("manual"):
        matches = matches[:1]
    metadata_items = []
    for item in matches:
        rating_key = encode_rating_key(item.id)
        metadata = service.metadata(item.id, lang)
        release_date = metadata.release_date
        poster = next(iter(metadata.posters or []), None)
        art = next(iter(metadata.art or []), None)
        data = _metadata_item(rating_key, metadata)
        data["title"] = metadata.title or item.title
        data["thumb"] = str(poster) if poster else getattr(item, "thumb", None)
        data["art"] = str(art) if art else None
        data["year"] = release_date.year if release_date else getattr(item, "year", None)
        metadata_items.append(data)
    media_container = {
        "MediaContainer": {
            "identifier": PROVIDER_ID,
            "offset": 0,
            "totalSize": len(metadata_items),
            "size": len(metadata_items),
            "Metadata": metadata_items,
        }
    }
    return JSONResponse(media_container)


@app.get("/metadata/{rating_key}")
def get_metadata(rating_key: str,
                 lang: str = Query(default="ja"),
                 plex_language: Optional[str] = Header(
                     default=None, alias="X-Plex-Language")):
    lang = plex_language or lang
    internal_id = decode_rating_key(rating_key)
    metadata = service.metadata(internal_id, lang)
    if metadata.title is None:
        raise HTTPException(status_code=404, detail="Metadata not found")
    return {
        "MediaContainer": {
            "identifier": PROVIDER_ID,
            "offset": 0,
            "totalSize": 1,
            "size": 1,
            "Metadata": [_metadata_item(rating_key, metadata)],
        }
    }


@app.get("/metadata/{rating_key}/images")
def get_images(rating_key: str,
               lang: str = Query(default="ja"),
               plex_language: Optional[str] = Header(
                   default=None, alias="X-Plex-Language")):
    lang = plex_language or lang
    metadata = service.metadata(decode_rating_key(rating_key), lang)
    images = []
    for resource in metadata.posters or []:
        images.append({
            "type": "coverPoster",
            "url": getattr(resource, "thumb", None) or str(resource),
        })
    for resource in metadata.art or []:
        images.append({
            "type": "background",
            "url": getattr(resource, "thumb", None) or str(resource),
        })
    return {
        "MediaContainer": {
            "identifier": PROVIDER_ID,
            "offset": 0,
            "totalSize": len(images),
            "size": len(images),
            "Image": images,
        }
    }


def _metadata_item(rating_key, metadata):
    release_date = metadata.release_date
    posters = metadata.posters or []
    art = metadata.art or []
    item = {
        "ratingKey": rating_key,
        "key": "/metadata/{}".format(rating_key),
        "guid": "{}://movie/{}".format(PROVIDER_ID, rating_key),
        "type": "movie",
        "title": metadata.title,
        "originallyAvailableAt": (
            release_date.date().isoformat()
            if hasattr(release_date, "date") else
            release_date.isoformat() if release_date else None
        ),
        "isAdult": True,
        "studio": metadata.studio,
        "summary": metadata.summary,
        "duration": metadata.duration,
        "year": release_date.year if release_date else None,
        "originalTitle": metadata.japanese_title,
        "titleSort": metadata.title_sort,
        "Genre": [{"tag": genre} for genre in sorted(metadata.genres or [])],
        "Role": [
            {
                "tag": str(person),
                "thumb": (
                    getattr(person.photo, "thumb", None) or str(person.photo)
                    if getattr(person, "photo", None) else None
                ),
                "order": index,
            }
            for index, person in enumerate(metadata.actresses or [])
        ],
        "Director": [
            {"tag": str(person)}
            for person in (metadata.directors or [])
        ],
        "Studio": [{"tag": metadata.studio}] if metadata.studio else [],
        "Image": [],
    }
    if posters:
        item["thumb"] = str(posters[0])
        item["Image"].append({
            "type": "coverPoster",
            "url": str(posters[0]),
            "alt": metadata.title or "",
        })
    if art:
        item["art"] = str(art[0])
        item["Image"].append({
            "type": "background",
            "url": str(art[0]),
            "alt": metadata.title or "",
        })
    if metadata.rating is not None:
        item["Rating"] = [{
            "type": "audience",
            "value": metadata.rating,
            "image": "imdb://image.rating",
        }]
    return item
