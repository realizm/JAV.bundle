from typing import Optional

from fastapi import APIRouter, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from .service import (
    ProviderService,
    decode_rating_key,
    encode_rating_key,
)
from .version import VERSION


PROVIDER_ID = "tv.plex.agents.custom.realizm.javbundle"
PROVIDER_TITLE = "JAV Metadata Provider"
SOURCE_PROVIDERS = (
    ("javlibrary", "JAVLibrary"),
    ("dmm", "DMM"),
    ("mgstage", "MGStage"),
    ("caribbean", "Caribbean"),
    ("caribbean-premium", "Caribbean Premium"),
    ("heyzo", "Heyzo"),
    ("1pondo", "1Pondo"),
    ("tokyohot", "TokyoHot"),
)

service = ProviderService()
source_services = {
    slug: ProviderService(individual_agent=agent_name)
    for slug, agent_name in SOURCE_PROVIDERS
}

app = FastAPI(title=PROVIDER_TITLE)


def create_provider_router(provider_id, title, path_prefix, service_getter):
    router = APIRouter(prefix=path_prefix)
    root_path = "" if path_prefix else "/"

    @router.get(root_path)
    def provider_info():
        return {
            "MediaProvider": {
                "identifier": provider_id,
                "title": title,
                "version": str(VERSION),
                "Types": [
                    {
                        "type": 1,
                        "Scheme": [{"scheme": provider_id}],
                    }
                ],
                "Feature": [
                    {
                        "type": "metadata",
                        "key": "/metadata",
                    },
                    {
                        "type": "match",
                        "key": "/match",
                    },
                ],
            }
        }

    @router.post("/match")
    def match(payload: Optional[dict] = None,
              name: str = Query(default=""),
              filename: str = Query(default=""),
              directory: str = Query(default=""),
              lang: str = Query(default="ja"),
              plex_language: Optional[str] = Header(
                  default=None, alias="X-Plex-Language")):
        payload = payload or {}
        name_value = payload.get("name") or payload.get("title") or name
        filename_value = (
            payload.get("filename") or payload.get("file") or filename)
        directory_value = payload.get("directory") or directory
        language = payload.get("lang") or plex_language or lang
        matches = service_getter().match(
            name_value, filename_value, directory_value, language)
        if not payload.get("manual"):
            matches = matches[:1]

        metadata_items = []
        for result in matches:
            rating_key = encode_rating_key(result.id)
            metadata = service_getter().metadata(result.id, language)
            release_date = metadata.release_date
            poster = next(iter(metadata.posters or []), None)
            art = next(iter(metadata.art or []), None)
            item = _metadata_item(rating_key, metadata, provider_id)
            item["title"] = metadata.title or result.title
            item["thumb"] = (
                str(poster) if poster else getattr(result, "thumb", None))
            item["art"] = str(art) if art else None
            item["year"] = (
                release_date.year if release_date
                else getattr(result, "year", None))
            metadata_items.append(item)

        return JSONResponse({
            "MediaContainer": {
                "identifier": provider_id,
                "offset": 0,
                "totalSize": len(metadata_items),
                "size": len(metadata_items),
                "Metadata": metadata_items,
            }
        })

    @router.get("/metadata/{rating_key}")
    def get_metadata(rating_key: str,
                     lang: str = Query(default="ja"),
                     plex_language: Optional[str] = Header(
                         default=None, alias="X-Plex-Language")):
        language = plex_language or lang
        internal_id = decode_rating_key(rating_key)
        metadata = service_getter().metadata(internal_id, language)
        if metadata.title is None:
            raise HTTPException(status_code=404, detail="Metadata not found")
        return {
            "MediaContainer": {
                "identifier": provider_id,
                "offset": 0,
                "totalSize": 1,
                "size": 1,
                "Metadata": [
                    _metadata_item(rating_key, metadata, provider_id)
                ],
            }
        }

    @router.get("/metadata/{rating_key}/images")
    def get_images(rating_key: str,
                   lang: str = Query(default="ja"),
                   plex_language: Optional[str] = Header(
                       default=None, alias="X-Plex-Language")):
        language = plex_language or lang
        metadata = service_getter().metadata(
            decode_rating_key(rating_key), language)
        images = [
            {
                "type": "coverPoster",
                "url": getattr(resource, "thumb", None) or str(resource),
            }
            for resource in (metadata.posters or [])
        ]
        images.extend(
            {
                "type": "background",
                "url": getattr(resource, "thumb", None) or str(resource),
            }
            for resource in (metadata.art or [])
        )
        return {
            "MediaContainer": {
                "identifier": provider_id,
                "offset": 0,
                "totalSize": len(images),
                "size": len(images),
                "Image": images,
            }
        }

    return router


app.include_router(
    create_provider_router(
        PROVIDER_ID,
        PROVIDER_TITLE,
        "",
        lambda: service,
    )
)

for slug, agent_name in SOURCE_PROVIDERS:
    source_id = "{}.{}".format(PROVIDER_ID, slug.replace("-", "."))
    source_title = "{} Metadata Provider".format(agent_name)
    app.include_router(
        create_provider_router(
            source_id,
            source_title,
            "/{}".format(slug),
            lambda source_slug=slug: source_services[source_slug],
        )
    )


def _metadata_item(rating_key, metadata, provider_id):
    release_date = metadata.release_date
    posters = metadata.posters or []
    art = metadata.art or []
    item = {
        "ratingKey": rating_key,
        "key": "/metadata/{}".format(rating_key),
        "guid": "{}://movie/{}".format(provider_id, rating_key),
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
