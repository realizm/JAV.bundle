# JAV Metadata Provider

[![test](https://github.com/realizm/JAV.bundle/actions/workflows/test.yml/badge.svg)](https://github.com/realizm/JAV.bundle/actions/workflows/test.yml)

A Dockerized Plex custom metadata provider for Japanese adult video movies. It uses JAVLibrary, DMM, MGStage, and studio websites to retrieve titles, release dates, studios, genres, cast, and artwork.

## Project background

The original JAV.bundle Plex agent was created by [Xavier-Lam](https://github.com/Xavier-Lam/JAV.bundle). This repository carries its metadata-scraping logic forward as a standalone Python 3 service that Plex can use as a custom metadata provider. The Docker deployment replaces installing a legacy Plex plug-in; the original source-selection and metadata-contribution design remains.

## Metadata and matching logic

The provider dispatches searches to enabled source agents. Each agent attempts to identify the video code from the title or filename, searches its source, and returns candidate matches. Candidates are ranked by match confidence; Plex receives the best candidate for an automatic match, or the ranked alternatives when it requests a manual match. Agent priority controls metadata contribution order, independently of match confidence.

The selected candidate identifies the source used to retrieve the main metadata record. The original contribution rules are retained: an agent normally fills fields that are still empty, while studio agents can replace selected fields such as Japanese title, release date, studio, series, and duration when their official-site information is more authoritative. When multiple resource contributions are available, poster, artwork, theme, and trailer resources are combined and ordered by source score. The current Plex response exposes poster and background artwork.

Partial agents enrich the main record without replacing its source. SeeSaaWiki can discover or correct actress names; Warashi and GFriends can add actress images.

| Source agent | Priority | Contribution |
| --- | ---: | --- |
| JAVLibrary | 900 | Primary catalog and metadata source for censored titles |
| DMM | 800 | Additional catalog, metadata, and artwork |
| MGStage | 500 | Official Prestige studio catalog and metadata |
| Caribbean, Caribbean Premium, Heyzo, 1Pondo, TokyoHot | 500 | Search and metadata from studio sites |
| SeeSaaWiki | -100 | Actress discovery and name correction |
| WarashiPornstars | -200 | Actress images |
| GFriends | -300 | Fallback actress images |

## Requirements

- Docker Engine with Docker Compose
- Plex Media Server 1.43.0 or later, with support for custom metadata providers

## Install with Docker Compose

Clone the repository and start the provider:

```shell
git clone https://github.com/realizm/JAV.bundle.git
cd JAV.bundle
docker compose up -d --build
```

Compose builds the local image `localhost/plex-jav-provider` and publishes the provider on port `8000`. Check that it is running:

```shell
docker compose ps
curl http://localhost:8000/
```

The root URL should return a Plex `MediaProvider` descriptor named **JAV Metadata Provider**.

### Integrated and source-specific providers

The root provider (`http://<host>:8000/`) remains the integrated provider. It searches all enabled sources, combines the results, and uses the existing priority and metadata-contribution rules.

The same server also exposes independent providers at these paths:

| Path | Provider |
| --- | --- |
| `/javlibrary` | JAVLibrary |
| `/dmm` | DMM |
| `/mgstage` | MGStage |
| `/caribbean` | Caribbean |
| `/caribbean-premium` | Caribbean Premium |
| `/heyzo` | Heyzo |
| `/1pondo` | 1Pondo |
| `/tokyohot` | TokyoHot |

Add a path as the provider base URL in Plex, for example `http://<docker-host-ip>:8000/dmm`. Each path advertises its own provider identifier and only searches that source. Source-specific routes ignore the `*_ENABLED` environment variables; those switches affect only the integrated root provider. Actress enrichment agents (SeeSaaWiki, WarashiPornstars, and GFriends) are used by the integrated provider and are not separate searchable providers.

### Connect Plex to the provider

Add the integrated or source-specific custom metadata provider in Plex and enter its base URL:

- Integrated provider: `http://jav-provider:8000` on a shared Docker network, or `http://<docker-host-ip>:8000` otherwise.
- Source-specific provider: append its path, e.g. `http://jav-provider:8000/dmm` or `http://<docker-host-ip>:8000/dmm`.

A Plex container should not use `localhost` to reach a provider running in another container.

Select **JAV Metadata Provider** for a Movie library. See Plex's [Metadata Providers documentation](https://developer.plex.tv/pms/index.html#section/API-Info/Metadata-Providers) for provider setup and API requirements.

## Configuration

Docker Compose reads an optional `.env` file from the repository directory. `PROXY`, `FLARESOLVERR_URL`, and `USER_AGENT` are shared by the integrated provider and all source-specific providers. FlareSolverr is used by JAVLibrary when configured.

```dotenv
# Global: optional proxy used by every provider; e.g. http://proxy.example:8080
PROXY=
# Global: FlareSolverr URL reachable from this container; e.g. http://flaresolverr:8191/v1
FLARESOLVERR_URL=
# Global: custom request User-Agent; e.g. JAVMetadataProvider/1.0
USER_AGENT=
# The *_ENABLED switches below affect only the integrated provider at /
JAVLIBRARY_ENABLED=true
DMM_ENABLED=true
MGSTAGE_ENABLED=true
SEESAAWIKI_ENABLED=true
GFRIENDS_ENABLED=true
WARASHIPORNSTARS_ENABLED=true
```

| Variable | Default | Description |
| --- | --- | --- |
| `PROXY` | empty | HTTP proxy URL |
| `FLARESOLVERR_URL` | empty | FlareSolverr API URL |
| `USER_AGENT` | empty | Custom HTTP User-Agent |
| `JAVLIBRARY_ENABLED` | `true` | Integrated provider only: include JAVLibrary |
| `DMM_ENABLED` | `true` | Integrated provider only: include DMM |
| `MGSTAGE_ENABLED` | `true` | Integrated provider only: include MGStage |
| `SEESAAWIKI_ENABLED` | `true` | Integrated provider only: enable SeeSaaWiki enrichment |
| `GFRIENDS_ENABLED` | `true` | Integrated provider only: enable GFriends enrichment |
| `WARASHIPORNSTARS_ENABLED` | `true` | Integrated provider only: enable Warashi image enrichment |

After changing environment variables, recreate the container:

```shell
docker compose up -d --force-recreate jav-provider
```

Do not commit `.env` files; they may contain proxy credentials or cookies. They are excluded from Git and Docker build contexts.

`JAV_SERIES_AS_COLLECTION` and `JAV_JAVLIBRARY_CF_CLEARANCE` are legacy Plex-agent settings and are not used by this standalone provider.

## Matching videos

Include the video code in the media title or filename, for example `JBD-226`. Uncensored titles should also include the studio name when needed to identify the source.

The provider advertises its Plex API at `GET /`, with matching at `POST /match` and metadata at `GET /metadata/{ratingKey}`.

## Development and tests

Install the test dependencies and run the automated provider tests:

```shell
python -m pip install -r requirements_test.txt
python -m pytest provider_tests -v
```

The optional live HTTP test fetches real source data and prints the request and response JSON. It reads proxy settings from `.env.test` and is skipped during the regular test run:

```powershell
$env:RUN_LIVE_HTTP_TESTS = "1"
python -X utf8 -m pytest provider_tests/test_provider_live.py -v -s
```

## Data sources and acknowledgements

Metadata is retrieved from [JAVLibrary](https://javlibrary.com), [DMM](https://www.dmm.co.jp), MGStage, and studio sites. Actress images may use data from the [GFriends project](https://github.com/xinxin8816/gfriends).

The original project was influenced by [JAVLibrary.bundle](https://github.com/w-k-io/JAVLibrary.bundle). Thanks to [w-k-io](https://github.com/w-k-io) and the [GFriends contributors](https://github.com/xinxin8816/gfriends).

See [LICENSE](./LICENSE) for license information.
