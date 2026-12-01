# Credit Union Dispute Investigation Agent

A portfolio demo for a duplicate-charge workflow. It uses synthetic transactions and fictional policies.

## Run on Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set GOOGLE_API_KEY locally, then run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000
```

Open http://localhost:8000/docs and call POST /investigations with
`{"case_id":"CASE-101","question":"Harbor Cafe billed me twice. Why?"}`.
Call GET /health to check whether Gemini is configured.

| Case | Expected verified decision | Expected citation |
| --- | --- | --- |
| CASE-101 | pending_authorization | DEMO-HOLD-01 |
| CASE-102 | human_review | DEMO-DISPUTE-02 |
| CASE-999 | missing_evidence | None |

## How it works

The API loads a synthetic ledger by case ID. Python decides the investigation
route. Gemini embeddings represent the question and policy text. FAISS ranks
policy documents by cosine similarity. The application accepts a citation only
when the policy applies to the ledger decision. Google ADK calls a read-only
evidence tool and Gemini drafts a summary for human review. The structured
decision and citation are taken from verified application data. No financial
actions are available. The model draft remains reviewable and may contain errors.

## JD coverage and verification

| Requirement | Project evidence |
| --- | --- |
| Python, microservice APIs and integrations | FastAPI with provider API calls and structured response |
| Google ADK, agents, prompt design | Gemini summary agent with a read-only evidence tool |
| RAG, embeddings and vector DB | Gemini embedding API and FAISS similarity index |
| Structured and unstructured data | Synthetic ledger rows and policy text |
| Guardrails and evaluation | Deterministic routing and citation checks, plus the test cases above |
| Reliability and latency | Bounded 503 retries, request deadline, latency and error logs |
| Deployment | Dockerfile with Cloud Run-compatible PORT configuration |

With the local server running, use `python evaluate.py` to check five live
scenarios and record latency. Review the emitted draft text for factual claims.

Run offline checks with `python -m unittest -v test_domain`. Live evaluation
and deployment require a configured Gemini account. When evaluating, record
the expected and actual route, citation, latency, and any unsupported claims
in the draft. Repeat with a paraphrased request for each known case.
The sample is a single service with remote provider calls. Multi-service
operations, load testing, fine-tuning, and live production support remain
outside the demonstrated scope.

## Container

```sh
docker build -t dispute-agent .
docker run --rm --env-file .env -p 8080:8080 dispute-agent
```

For Cloud Run, deploy the container to an authorized GCP project, keep access
authenticated, and supply GOOGLE_API_KEY through Secret Manager. Verify health
and all three scenarios before presenting a deployed URL.

## ADK tool and API

| Interface | Purpose |
| --- | --- |
| `get_verified_dispute_evidence` | Read-only ADK tool that supplies the ledger evidence and applicable policy for the Gemini draft |
| `GET /health` | Reports service status and whether Gemini credentials are configured |
| `POST /investigations` | Returns the decision, transactions, applicable policy, retrieval scores, generated draft, and latency when available |

**Stack:** Python, Google ADK, Gemini 3.5 Flash-Lite, Gemini embeddings, FAISS, FastAPI, Uvicorn, and Docker.

## Verified local demo

Four offline unit tests and all five live evaluation scenarios passed locally.
For CASE-101, FAISS ranked the dispute policy first (0.7073) and the hold policy
second (0.6772). The application selected the hold policy because its category
matched the ledger decision. The API returned the cited draft in 3,560 ms on that run.

| Evidence | Screenshot |
| --- | --- |
| Four offline tests | [Unit tests](screenshots/offline-unit-tests.png) |
| Five live scenarios | [Live evaluation](screenshots/live-evaluation-results.png) |
| Pending authorization and applicable hold policy | [CASE-101](screenshots/case-101-pending-authorization.png) |
| Two posted charges flagged for human review | [CASE-102](screenshots/case-102-human-review.png) |
| API status and provider configuration | [Health check](screenshots/api-health-check.png) |

## License

[MIT](LICENSE)
