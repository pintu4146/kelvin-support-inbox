# Kelvin Support Inbox

A local email auto-responder for routine service questions. It reads an inbox and a ticket export, generates time-stamped replies in English or Hinglish, and shows agents what needs their attention. **Delivery is simulated.** The sample has no sender addresses or proof of ticket ownership. There is no outbound mail adapter.

[Client note](CLIENT-NOTE.md) · [All 24 decisions](output/decisions.json) · [Eight replies](output/outbox.json) · [Download the offline inbox](https://github.com/pintu4146/kelvin-support-inbox/raw/refs/heads/main/output/inbox.html)

## Run

Use Python 3.11+ from the repository root. The web backend is **FastAPI** served by Uvicorn. The classifier runs locally without an API key.

Start the dashboard in one command with [uv](https://docs.astral.sh/uv/).

```sh
uv run --with-requirements requirements.txt python run.py --serve
```

With regular Python, install the dependencies once in your virtual environment, then start the same server.

```sh
python -m pip install -r requirements.txt
python run.py --serve
```

Open [the dashboard](http://127.0.0.1:8765/) and choose **Test email**. Run the example, then add “There’s a burning smell” and run it again. The appointment reply should become a handoff to the safety lead. Each trial starts at the export time with no previous messages and leaves the sample outputs unchanged. Stop with Ctrl+C.

**Offline replay** works with just `python run.py`. It prints the decisions and rebuilds the three files in `output/` using the standard library. Open `output/inbox.html` to review them without a server. The test email form requires FastAPI.

## FastAPI backend

[Routes](kelvin/api/routes.py) and [Pydantic models](kelvin/api/schemas.py) define the API. The dashboard loads its data from the API. You can also run the app directly with `python -m uvicorn api:app --port 8765` to serve the bundled sample without writing reports.

| Method | Path | Result |
| --- | --- | --- |
| GET | [`/api/inbox`](http://127.0.0.1:8765/api/inbox) | Masked emails, ticket evidence and decisions |
| GET | [`/api/outbox`](http://127.0.0.1:8765/api/outbox) | Simulated replies with original message IDs |
| POST | `/api/trial` | A single decision for a JSON object with `subject` and `body` |
| GET | [`/healthz`](http://127.0.0.1:8765/healthz) | Health check after startup |
| GET | [`/docs`](http://127.0.0.1:8765/docs) | Interactive API documentation |

## Architecture

The [app factory](kelvin/main.py) creates a FastAPI instance with its own lifespan. Startup validates the file, indexes the tickets once and replays the inbox before accepting requests. Each worker holds a separate snapshot in memory. A trial reuses its worker’s ticket index with fresh conversation history.

| Module | Responsibility |
| --- | --- |
| [`kelvin/api/`](kelvin/api/) | HTTP routing, Pydantic contracts, dependency injection and validation errors |
| [`kelvin/service.py`](kelvin/service.py) | The inbox, outbox and isolated test-email operations shared by both entry points |
| [`kelvin/domain/`](kelvin/domain/) | Masking, ticket matching, classification, ordered triage, reply eligibility and templates |
| [`kelvin/source.py`](kelvin/source.py) | File loading and input validation |
| [`kelvin/reports.py`](kelvin/reports.py) | Write each JSON and HTML report through a temporary file, then replace the target |
| [`kelvin/web/`](kelvin/web/) | Assemble the HTML, CSS and JavaScript for the served dashboard and standalone file |
| [`kelvin/cli.py`](kelvin/cli.py) | Parse arguments, generate offline files and optionally start Uvicorn with the completed replay |

Only the HTTP layer needs FastAPI. [`api.py`](api.py) remains the ASGI entry point. [`run.py`](run.py) remains the command-line entry point. For a factory launch use `python -m uvicorn kelvin.main:create_app --factory --port 8765`.

### Configuration

| Setting | Default | Effect |
| --- | --- | --- |
| `KELVIN_INPUT` | `sample.json` | Path to a fictional inbox and ticket export. An explicit CLI input takes precedence. |
| `KELVIN_DOCS` | `true` | Set to `false` to disable Swagger UI, ReDoc and the OpenAPI endpoint. |
| `--output` | `output/` | CLI directory for generated reports |
| `--port` | `8765` | Local port for `run.py --serve` |

Restart after changing the snapshot. An unreadable file, duplicate message ID or invalid timestamp stops startup. Incomplete appointment details go to human review. HTTP responses specify `Cache-Control: no-store`. Keep the demo on loopback with fictional data. It has no authentication or live mailbox connection.

### Verify changes

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
python -m ruff check .
python -m ruff format --check .
```

The tests check routing decisions, isolation between two running apps, validation without echoing email text, and agreement between the API and saved reports. To check output reproducibility run `python run.py` followed by `git diff --exit-code -- output/`.

## What came out

| Decision | Count | Message IDs |
| --- | ---: | --- |
| Reply with a future service window | 6 | m05, m09, m12, m17, m19, m24 |
| Reply with no ETA | 2 | m04 unassigned, m10 awaiting a part |
| Check dispatch or an earlier contact | 4 | m01, m07, m15, m22 |
| Escalate safety, complaints or sensitive documents | 4 | m03, m08, m11, m20 |
| Review a refund, cancellation or new booking | 4 | m02, m13, m18, m23 |
| Verify an incomplete or missing ticket | 2 | m14, m21 |
| Route outside customer support | 2 | m06 supplier, m16 sales |

Search **SR-40099** to compare m12 with m22. The second enquiry links to the first and gets no repeat reply. Search **SR-40112** for three contacts before the scheduled window ended. A scheduled visit doesn’t establish arrival. Click **1 urgent** to see the safety escalation.

**Looks right** records agreement. **Correct** stores a proposed action and note or revised wording. **Export review** downloads all original decisions alongside feedback. Changes stay in the current browser when storage is available. Export before closing, especially when opening a local file. The demo has no shared database, automatic retraining or live delivery.

## How a reply earns its place in the outbox

1. [The replay engine](kelvin/domain/replay.py) orders mail by receipt time, masks the supplied personal number formats, and extracts service references from both subject and body. It accepts `sr 40133` and rejects `SR-4011`. One ticket can link several emails without proving that they came from the same sender.
2. [The intent classifier](kelvin/domain/intent.py) uses a small local nearest-neighbour classifier. It compares the masked message with hand-written examples using cosine similarity on binary TF-IDF features. A status match needs a score of 0.60 and a lead of 0.15 over the closest other example. These are pilot thresholds tuned against this sample, without an independent accuracy estimate.
3. [Triage](kelvin/domain/triage.py) and [reply eligibility rules](kelvin/domain/policy.py) override the prediction for risks and operational requests. Only familiar status wording with one unambiguous ticket can proceed. The export must precede or equal receipt on the same local day. Closed records, invalid slots, same-day visits and repeats go to people. The model never supplies facts. Templates use only the matched record and snapshot time.
4. [The inbox service](kelvin/service.py) prepares the decisions and outbox for both FastAPI and the offline [review screen](kelvin/web/index.html). Each reply has an `in_reply_to` pointing to the sample ID. Replays replace the outbox so running the command twice does not append duplicates.

The [fictional fixture](sample.json) is the supplied file with a phone number and Aadhaar number masked. To compare with the original download, run `python run.py client-inbox.json --output comparison`. I verified that both inputs give identical results. The brief says Thursday, but the recorded timestamps are Friday 11 December 2026. The replay uses those timestamps in IST, independent of today's date. Two of the 13 “open” tickets are closed.

## At 1,800 emails per week

That is about 7,800 messages a month. If the same mix held, the tool would generate 600 replies a week. One day cannot establish that rate. At an assumed 20 seconds to check each of those replies, that is about 3 hours 20 minutes of weekly review across the team, plus handling the remaining mail.

The local classifier has **$0 model API cost**. For planning, allow $20/month for one small worker and $10/month for storage and logs, about **$30/month** or **$0.004 per inbound message**. These are budget assumptions, excluding staff, integration work and any mailbox or ticket-system licensing.

Before live use, connect a shared mailbox and current ticket lookup. Match the verified sender to the customer, suppress automated senders, check for a newer reply, and record each provider message ID in a durable queue before sending. Restrict access to sensitive cases, assign urgent alerts, log only necessary fields and give the team a pause switch. Start with review only and audit errors before enabling a small set of future-visit replies.

**What I’d change first** is the evidence behind the decision threshold. The vocabulary gate will miss legitimate phrasing, and keyword rules can miss unfamiliar hazards. I’d label a separate week of real cases with the team, measure incorrect replies and missed escalations by language, and turn each correction into a regression case before widening coverage. The masking here is specific to the sample. Keep real customer data out of this demo and the public repository.
