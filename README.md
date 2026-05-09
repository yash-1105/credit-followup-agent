# 💼 Finance Credit Follow-Up Email Agent
### TCI AI Enablement Internship Project

> An AI-powered, fully local credit follow-up agent that automatically classifies overdue invoices by severity stage and generates personalised, tone-calibrated payment reminder emails using a local Ollama/Mistral LLM — with a full audit trail and legal escalation path.

---

## 1. Problem Statement

Travel Corporation India (TCI) manages a high volume of B2B invoices across a large portfolio of travel trade clients. Manual credit follow-up is time-consuming, inconsistent in tone, and prone to human error — leading to inflated Days Sales Outstanding (DSO) and strained client relationships. Finance teams waste hours drafting repetitive emails that vary in urgency and professionalism depending on who wrote them. There is no systematic escalation path for severely overdue accounts, increasing the risk of write-offs.

---

## 2. Solution Overview

This agent automates the entire credit follow-up workflow end-to-end:

- **Reads** live invoice data from a CSV (extensible to ERP/Excel)
- **Classifies** each overdue invoice into one of five escalation stages based on `days_overdue`
- **Generates** personalised, stage-appropriate emails via a locally running Mistral 7B LLM (no API cost, no data leaving the machine)
- **Validates** every LLM response using a Pydantic schema before logging
- **Routes** severely overdue accounts (30+ days) to a legal escalation flag instead of sending email
- **Logs** every action to a structured JSON audit trail for compliance
- **Displays** a colour-coded Rich terminal summary after every run

---

## 3. Agent Architecture

```
data/invoices.csv
       │
       ▼
 ┌─────────────┐
 │  DataLoader  │  load_invoices() — pandas, datetime parse, validation
 └──────┬──────┘
        │
        ▼
 ┌──────────────┐
 │ TriggerLogic │  get_overdue_invoices() — filters days_overdue >= 1
 └──────┬───────┘
        │
        ▼
 ┌────────────────┐
 │ StageClassifier│  classify_stage() — maps days_overdue → stage 1–4 / escalate
 └───────┬────────┘
         │
    ─────┴──────────────────────────────────┐
    │                                        │
    ▼                                        ▼
┌──────────────────────┐        ┌─────────────────────────┐
│    EmailGenerator    │        │    EscalationHandler    │
│  (Ollama / Mistral)  │        │  (Flag for Legal Review)│
│                      │        │                         │
│ • System prompt      │        │ • log_escalation()      │
│ • Stage user prompt  │        │ • Rich red Panel alert  │
│ • JSON validation    │        │ • No email sent         │
│   (Pydantic)         │        └────────────┬────────────┘
└───────────┬──────────┘                     │
            │                                │
            └──────────────┬─────────────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │   AuditLogger   │
                  │                 │
                  │ • log_email()   │
                  │ • log_escal..() │
                  │ • save()        │
                  │ • print_summary │
                  └────────┬────────┘
                           │
                           ▼
                  output/audit_log.json
```

---

## 4. Tech Stack

| Layer | Technology | Reason |
|---|---|---|
| **LLM** | Ollama + Mistral 7B | Fully local — no API cost, no data leaves the machine, good structured JSON output, privacy-safe for financial PII |
| **Agent Logic** | Custom Python pipeline | Lightweight and transparent; no framework overhead for a linear, deterministic workflow |
| **Data** | pandas + CSV | Simple, portable, zero DB dependency; extensible to Excel/ERP exports |
| **Validation** | Pydantic v2 | Enforces strict `{subject, body}` schema on every LLM response; prevents hallucinated structure |
| **Logging** | JSON + Rich | Machine-readable audit trail + human-readable terminal output with colour coding |
| **Environment** | python-dotenv | Secure config management; secrets never hardcoded |
| **Testing** | pytest | Verifiable unit and integration tests for each module |

---

## 5. Setup Instructions

### Prerequisites

1. **Install Ollama** — [https://ollama.com/download](https://ollama.com/download)
2. **Pull the model:**
   ```bash
   ollama pull mistral
   ```
3. **Verify Ollama is running:**
   ```bash
   ollama list
   ```

### Install & Run

```bash
# 1. Clone the repository
git clone <repo-url>
cd credit-followup-agent

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — set OLLAMA_MODEL, OLLAMA_HOST, DRY_RUN, SENDER_EMAIL

# 5. Run the agent
python main.py
```

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_MODEL` | `mistral` | Local LLM model name |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server endpoint |
| `DRY_RUN` | `true` | `true` = preview only; `false` = live send |
| `SENDER_EMAIL` | `finance@tci.in` | From address for outbound emails |

---

## 6. Tone Escalation Matrix

| Stage | Trigger | Tone | Key Message | Call to Action |
|---|---|---|---|---|
| **Stage 1** | 1–7 days overdue | Warm & Friendly | Gentle reminder, assume oversight | Pay via link at your earliest convenience |
| **Stage 2** | 8–14 days overdue | Polite but Firm | Prior reminder acknowledged; payment still outstanding | Confirm a specific payment date by return email |
| **Stage 3** | 15–21 days overdue | Formal & Serious | Third follow-up; delay impacting credit standing | Respond or pay within 48 hours |
| **Stage 4** | 22–30 days overdue | Stern & Urgent | Final notice before legal referral | Pay or confirm within 24 hours to avoid legal action |
| **Escalation** | 31+ days overdue | Legal Escalation | Account referred to Finance Manager for legal review | No automated email — manual intervention required |

---

## 7. Security Mitigations

| Risk | Mitigation |
|---|---|
| **Prompt Injection** | Strict JSON-only output schema enforced at the system prompt level; all responses validated by Pydantic before use |
| **PII / Data Privacy** | Fully local LLM via Ollama — invoice data never leaves the machine; no cloud API calls |
| **API Key Exposure** | No external API keys required; all config managed via `.env` which is excluded from version control via `.gitignore` |
| **LLM Hallucination** | All invoice fields (amount, dates, names, invoice numbers) are explicitly injected from the data source; Pydantic rejects responses that deviate from the `{subject, body}` schema |
| **Unauthorised Access** | Agent runs locally with no exposed HTTP endpoint; no authentication surface |
| **Email Spoofing** | `DRY_RUN=true` by default in all non-production environments; SPF, DKIM and DMARC records recommended for the `tci.in` sending domain in production |

---

## 8. LLM & Framework Decision Log

### Why Ollama + Mistral 7B (not GPT-4 / Gemini / Claude)?

| Factor | Decision |
|---|---|
| **Cost** | Zero API cost. No per-token billing. Suitable for high-volume invoice runs. |
| **Privacy** | Invoice data contains client PII and financial figures. A local LLM eliminates data residency and GDPR/DPDP compliance concerns entirely. |
| **JSON Output** | Mistral 7B reliably follows JSON-only output instructions when given a strong system prompt, making it practical for structured agentic workflows. |
| **Latency** | On Apple Silicon (M-series), Mistral 7B generates a full email in ~15–30 seconds — acceptable for a batch job that runs once daily. |
| **Offline capability** | Runs without internet connectivity — suitable for restricted corporate environments. |

### Why a Custom Pipeline (not LangChain / LlamaIndex)?

The follow-up workflow is a **linear, deterministic pipeline** with no branching retrieval, multi-agent coordination, or complex memory management. Introducing LangChain would add thousands of lines of abstraction for no functional gain. The custom pipeline keeps the codebase transparent, debuggable, and easy to onboard for new engineers.

### Why pandas + CSV (not a database)?

Invoice data for a pilot is well-served by CSV — it is portable, editable by finance staff in Excel, and requires no DB infrastructure. When scaled to production, the `load_invoices()` function can be swapped for a SQLAlchemy/ERP connector with zero changes to downstream modules.

---

## 9. License

```
MIT License

Copyright (c) 2026 Travel Corporation India — AI Enablement Internship

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
