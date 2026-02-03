# Project 1: AWS Bedrock RAG Assistant with Bandit-Tuned Retrieval (RLM-lite)

## One-sentence pitch
Build a small RAG API on AWS Bedrock that answers questions over a private document set with citations, and uses a contextual bandit (Thompson Sampling) to learn which retrieval/prompt configuration produces the best outcomes.

---

## 1) Success criteria (definition of done)
- [ ] Ingest documents into a vector store with stable chunk IDs and metadata.
- [ ] `POST /chat` returns: answer + citations (doc + chunk ids) + chosen config arm + latency.
- [ ] `POST /feedback` records thumbs up/down tied to request_id and arm.
- [ ] Bandit selects among 4 arms and updates win rates.
- [ ] Offline eval script runs ~30 queries and outputs a report (markdown or JSON).
- [ ] README includes architecture, tradeoffs, and demo steps.

---

## 2) Scope and constraints
### In scope
- Minimal RAG (chunk, embed, retrieve, generate with citations).
- AWS-hosted runtime (ECS Fargate preferred for dependency flexibility).
- Bandit loop using explicit thumbs feedback and simple Thompson Sampling.
- Basic guardrails: "no evidence, no answer" behavior when retrieval confidence is weak.

### Out of scope (explicitly)
- True RLHF, PPO, reward models, or preference modeling at scale.
- Multi-agent orchestration, complex tool chains, or long-running workflows.
- Full auth system (optional: simple API key in header).
- Full UI (optional: basic Streamlit page if time remains).

---

## 3) Architecture (target)
### Components
1. **Ingestion script**
   - Input: PDFs, MD, TXT from `./docs/`
   - Output: vector store entries with metadata
2. **RAG service**
   - FastAPI app in Docker
   - Endpoints: `/chat`, `/feedback`, `/health`
3. **Vector store**
   - Option A (AWS-native): OpenSearch Serverless vector index
   - Option B (fastest): FAISS inside container (still hosted on AWS)
4. **Bandit state + interaction logs**
   - DynamoDB table: `rag_bandit_stats`
   - DynamoDB table: `rag_interactions` (request_id keyed)
5. **LLM + embeddings**
   - AWS Bedrock model for generation
   - Bedrock embeddings model

### Data flow
1. Ingest docs -> chunk -> embed -> upsert vectors with metadata.
2. `/chat`:
   - pick arm via Thompson Sampling
   - retrieve top_k chunks
   - generate answer with citations
   - log interaction
3. `/feedback`:
   - update interaction with reward
   - update arm stats in `rag_bandit_stats`

---

## 4) Decisions (make these first)
### Default choices (recommended)
- Runtime: ECS Fargate
- Vector store: OpenSearch Serverless vector index
- Bandit arms (4 total):
  - Arm A: top_k=4, prompt=A
  - Arm B: top_k=4, prompt=B
  - Arm C: top_k=8, prompt=A
  - Arm D: top_k=8, prompt=B
- Chunking:
  - chunk_size=700 chars, overlap=120 chars (fixed for v1)
- Guardrail threshold:
  - if max similarity < threshold OR retrieved text length too small -> respond "Insufficient evidence in the documents."

### Alternatives (if time issues)
- Use FAISS locally + S3 for doc storage, skip OpenSearch.
- Use a single DynamoDB table for both stats and interactions.

---

## 5) Repo layout
- `README.md`
- `docs/` (input documents)
- `ingest/`
  - `ingest.py`
  - `chunking.py`
  - `opensearch_client.py` (or `faiss_store.py`)
- `service/`
  - `main.py` (FastAPI)
  - `rag.py` (retrieve + prompt + generation)
  - `bandit.py` (Thompson Sampling)
  - `schemas.py` (Pydantic models)
  - `logging.py`
- `infra/` (Terraform or CDK, minimal)
- `eval/`
  - `questions.jsonl`
  - `run_eval.py`
  - `report.md` (generated)

---

## 6) API design
### POST /chat
**Request**
- `session_id` (string)
- `question` (string)
- Optional: `max_tokens`, `temperature` (default stable values)

**Response**
- `request_id` (string)
- `answer` (string)
- `citations` (list)
  - `doc_id`
  - `chunk_id`
  - `snippet` (short excerpt, 200 chars max)
- `arm_id` (string)
- `retrieval`
  - `top_k`
  - `scores` (optional list)
- `latency_ms`

### POST /feedback
**Request**
- `request_id`
- `reward` (int, 1 for thumbs up, 0 for thumbs down)

**Response**
- `ok` (bool)

---

## 7) Data model (DynamoDB)
### Table: rag_bandit_stats
Partition key: `arm_id`
Attributes:
- `wins` (int)
- `losses` (int)
- `updated_at` (ISO string)

### Table: rag_interactions
Partition key: `request_id`
Attributes:
- `session_id`
- `question`
- `arm_id`
- `retrieved` (list of {doc_id, chunk_id, score})
- `answer_hash` (string, optional)
- `reward` (int, nullable)
- `created_at`
- `latency_ms`

---

## 8) Bandit logic (Thompson Sampling)
- For each arm:
  - prior: Beta(1, 1)
  - posterior: Beta(1 + wins, 1 + losses)
- Selection per request:
  - sample p_i ~ Beta(...)
  - choose arm = argmax(p_i)
- Update:
  - reward=1 -> wins++
  - reward=0 -> losses++

Notes:
- Keep arms small (4) to learn with few samples.
- Treat missing reward as "unknown" not a loss.

---

## 9) RAG prompting
### Prompt A (concise, grounded)
- System: You answer using only the provided context. If not supported, say you do not have enough information.
- Provide citations in a structured way.

### Prompt B (more explanatory)
- Same grounding rules but allow more explanation, still must cite.

Citation format rule:
- For each factual claim, include at least one citation chunk_id.

---

## 10) Evaluation plan (offline)
### Dataset
- `eval/questions.jsonl`: 30 lines
  - `id`, `question`, `expected_doc_id` (optional), `notes`

### Metrics
- Citation rate: percent responses with >=1 citation
- Refusal quality: percent of "insufficient evidence" when retrieval confidence is low
- Retrieval hit rate: if expected_doc_id provided, whether it appears in top_k
- Average latency

### Report
- Generate `eval/report.md` with:
  - summary table by arm_id
  - 5 worst examples (lowest confidence or wrong doc)
  - 5 best examples

---

## 11) Implementation checklist (10-hour plan)
### Hour 0 to 1: setup
- [ ] Create repo structure
- [ ] Dockerfile for service
- [ ] Minimal config handling (env vars)

### Hour 1 to 3: ingestion
- [ ] Text extraction (PDF and text)
- [ ] Chunking + IDs (doc_id + chunk_index)
- [ ] Embedding calls via Bedrock
- [ ] Upsert to vector store with metadata

### Hour 3 to 5: chat endpoint
- [ ] Implement retrieve top_k
- [ ] Implement prompt template A and B
- [ ] Generate via Bedrock
- [ ] Build citations from retrieved chunks
- [ ] Log interaction to DynamoDB

### Hour 5 to 7: bandit
- [ ] bandit selection function
- [ ] bandit stats read/write
- [ ] feedback endpoint updates stats + interaction record

### Hour 7 to 9: eval + hardening
- [ ] build eval runner for 30 questions
- [ ] compute metrics and write report
- [ ] add basic guardrails and error handling

### Hour 9 to 10: polish
- [ ] README with architecture and tradeoffs
- [ ] demo script with 3 example questions
- [ ] cost controls and environment notes

---

## 12) Environment variables
- `AWS_REGION`
- `BEDROCK_MODEL_ID`
- `BEDROCK_EMBED_MODEL_ID`
- `OPENSEARCH_ENDPOINT` (if using OpenSearch)
- `DDB_STATS_TABLE`
- `DDB_INTERACTIONS_TABLE`
- `LOG_LEVEL`

---

## 13) Cost and safety controls
- [ ] cap max_tokens and context size
- [ ] enforce top_k limits
- [ ] do not log raw full prompt and full answer by default
- [ ] redact likely PII patterns in logs

---

## 14) Interview mapping: JD -> this project (talking points)

### JD: "Executes creative software solutions... think beyond routine"
- Bandit-tuned RAG is a practical “learning system” upgrade over static RAG.
- You can explain the design choice: bandits optimize configs with limited feedback faster than full RLHF.

### JD: "Develops secure high-quality production code"
- FastAPI service with strict schemas, input validation, and safe defaults.
- Guardrails: “answer only from context,” refusal threshold, and citation enforcement.
- Logging discipline: avoid storing raw prompts/answers by default; redact likely PII.

### JD: "Testing and operational stability"
- Offline eval harness for regression testing on a fixed question set.
- Metrics: citation rate, retrieval hit rate, refusal quality, latency.
- Clear failure modes documented with mitigations.

### JD: "Automation and continuous delivery"
- Containerized service + repeatable infra (Terraform/CDK minimal).
- CI checks: lint + unit tests (bandit selection logic, prompt formatting, schema validation).
- Optional: GitHub Actions to build/push image and deploy to ECS.

### JD: "Application resiliency and security"
- Rate-limit (optional), timeouts/retries around Bedrock calls.
- Circuit-breaker behavior: if vector store down, fail closed (no hallucinated answers).
- Structured error responses and health endpoint.

### JD: "Practical cloud native experience"
- AWS-native stack: Bedrock + ECS Fargate + OpenSearch Serverless + DynamoDB + CloudWatch.
- You can discuss why Fargate (deps, scaling, operational simplicity) vs Lambda.

### JD: "Developing AI/ML solutions... productionize end-to-end"
- End-to-end lifecycle: ingest -> serve -> collect feedback -> optimize -> evaluate.
- Demonstrates operationalization rather than a notebook demo.

### JD: "NLP and its applications"
- Core NLP workflow: retrieval, grounding, prompting, and safe generation.
- Error modes (prompt injection, hallucination) and defenses.

### JD: "Lead evaluation sessions with vendors/teams"
- This project naturally supports model/vendor comparisons:
  - run eval harness across different Bedrock models and compare metrics and cost/latency.

### JD: "Leads communities of practice / drives awareness"
- You can frame it as a reusable internal template:
  - a small “RAG starter kit” with eval + observability + safety patterns.

### JD: "Financial services / IT systems" (preferred)
- Use finance-flavored docs/questions:
  - policies, runbooks, incident postmortems, controls, SDLC standards.
- Emphasize auditability: citations + logged retrieval metadata.

### JD: "Python proficiency"
- Python end-to-end: ingest pipeline, FastAPI service, eval harness, and infra scripting.

### JD: Mentorship / code review
- Include a `CONTRIBUTING.md` that documents:
  - style rules, testing, and how to add an arm/config safely.

---

## 15) Interview-ready 60-second story (script)
- "I built a Bedrock-based RAG service on AWS that answers questions over private docs with citations. 
  To avoid the common ‘static RAG’ problem, I added a lightweight contextual bandit using Thompson Sampling that learns which retrieval and prompt configuration performs best based on user thumbs feedback. 
  I treated it like a production service: containerized FastAPI, DynamoDB for interaction logs and bandit stats, OpenSearch vector index, and an offline evaluation harness that reports citation rate, retrieval hit rate, refusal quality, and latency. 
  The main engineering focus was stability and trust: refuse when evidence is weak, cite every claim, keep logs safe, and make it easy to regression test changes."

