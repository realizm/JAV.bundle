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

### Connect Plex to the provider

Add a custom metadata provider in Plex and enter its base URL:

- If Plex and the provider share a Docker network, use `http://jav-provider:8000`.
- Otherwise, use `http://<docker-host-ip>:8000`. A Plex container should not use `localhost` to reach a provider running in another container.

Select **JAV Metadata Provider** for a Movie library. See Plex's [Metadata Providers documentation](https://developer.plex.tv/pms/index.html#section/API-Info/Metadata-Providers) for provider setup and API requirements.

## Configuration

Docker Compose reads an optional `.env` file from the repository directory. Set only the values you need; the defaults are shown below.

```dotenv
JAV_SERIES_AS_COLLECTION=true
JAV_PROXY=
JAV_FLARESOLVERR_URL=
JAV_USER_AGENT=
JAV_JAVLIBRARY_ENABLED=true
JAV_JAVLIBRARY_CF_CLEARANCE=
JAV_DMM_ENABLED=true
JAV_MGSTAGE_ENABLED=true
JAV_SEESAAWIKI_ENABLED=true
JAV_GFRIENDS_ENABLED=true
JAV_WARASHIPORNSTARS_ENABLED=true
```

| Variable | Default | Description |
| --- | --- | --- |
| `JAV_SERIES_AS_COLLECTION` | `true` | Create collections from series |
| `JAV_PROXY` | empty | HTTP proxy URL |
| `JAV_FLARESOLVERR_URL` | empty | FlareSolverr API URL |
| `JAV_USER_AGENT` | empty | Custom HTTP User-Agent |
| `JAV_JAVLIBRARY_ENABLED` | `true` | Enable JAVLibrary |
| `JAV_JAVLIBRARY_CF_CLEARANCE` | empty | JAVLibrary Cloudflare clearance cookie |
| `JAV_DMM_ENABLED` | `true` | Enable DMM |
| `JAV_MGSTAGE_ENABLED` | `true` | Enable MGStage |
| `JAV_SEESAAWIKI_ENABLED` | `true` | Enable SeeSaaWiki |
| `JAV_GFRIENDS_ENABLED` | `true` | Enable GFriends |
| `JAV_WARASHIPORNSTARS_ENABLED` | `true` | Enable WarashiPornstars |

After changing environment variables, recreate the container:

```shell
docker compose up -d --force-recreate jav-provider
```

Do not commit `.env` files; they may contain proxy credentials or cookies. They are excluded from Git and Docker build contexts.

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
