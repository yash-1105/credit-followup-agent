# 📊 Presentation Outline
## Finance Credit Follow-Up Email Agent — TCI AI Enablement Internship

> **Format:** 10 slides | ~15–20 minutes including live demo

---

## Slide 1 — Title

**Finance Credit Follow-Up Email Agent**
*Automating B2B Invoice Recovery with a Local LLM*

- TCI AI Enablement Internship — 2026
- Travel Corporation India | Finance Technology Initiative
- Presenter: [Your Name]
- Mentor / Supervisor: [Name, Designation]

> *Visual suggestion: TCI logo + terminal screenshot of the agent running*

---

## Slide 2 — The Problem

**B2B Credit Follow-Up is Slow, Inconsistent, and Manual**

- **DSO (Days Sales Outstanding)** is a key financial health metric —
  every additional day of delay costs working capital
- TCI's finance team manually drafts follow-up emails per client,
  per invoice — a process that is time-consuming and inconsistent in tone
- No structured escalation path means severely overdue accounts
  often get the same gentle reminder as mildly overdue ones
- Human oversight means some invoices are simply missed entirely

**Business Impact:**
- Higher DSO → reduced cash flow
- Inconsistent tone → damaged client relationships
- No audit trail → compliance and dispute resolution risk

> *Visual suggestion: DSO formula, a before/after table of manual vs. automated effort*

---

## Slide 3 — Solution Overview

**What the Agent Does — End to End**

```
Read CSV → Classify Stage → Generate Tone-Calibrated Email (Local LLM)
                                      ↓
                            Validate Output (Pydantic)
                                      ↓
                     ┌────────────────┴────────────────┐
                     │                                  │
              Log & Preview                    Flag for Legal Review
              (Dry Run / Send)                 (30+ days overdue)
                     │                                  │
                     └──────────── AuditLogger ─────────┘
                                        ↓
                               audit_log.json
```

- **8 emails** generated and previewed in a single run (dry mode)
- **2 accounts** automatically escalated to Finance Manager
- **0 manual effort** after initial setup
- All invoice data stays on-machine — **no cloud API calls**

---

## Slide 4 — Agent Architecture

**Module Breakdown**

| Module | Responsibility |
|---|---|
| `data_loader.py` | Load & validate CSV; parse dates; enforce schema |
| `trigger_logic.py` | Filter overdue invoices; classify into 5 stages |
| `email_prompts.py` | Build system & user prompts with injected invoice fields |
| `email_generator.py` | Call Ollama; strip fences; parse JSON; validate with Pydantic |
| `escalation_handler.py` | Log escalation; display Rich warning panel |
| `audit_logger.py` | Persist all actions to JSON; print colour-coded summary |
| `main.py` | Orchestrate full pipeline; manage counters; display results |

> *Visual suggestion: Architecture ASCII diagram from README, styled as a flow diagram*

**Key design principle:** Each module is independently testable and has a single responsibility — swap out the LLM, data source, or delivery mechanism with zero changes to other modules.

---

## Slide 5 — Tone Escalation Matrix

**5 Stages, 5 Different Voices — Same Data, Different Impact**

| Stage | Trigger | Tone | Key Message | Call to Action |
|---|---|---|---|---|
| **1** | 1–7 days | Warm & Friendly | Gentle nudge, assume oversight | Pay via link at your earliest convenience |
| **2** | 8–14 days | Polite but Firm | Acknowledged prior reminder, still outstanding | Confirm a payment date by return email |
| **3** | 15–21 days | Formal & Serious | Third follow-up; credit terms at risk | Respond or pay within **48 hours** |
| **4** | 22–30 days | Stern & Urgent | Final notice before legal escalation | Pay or confirm within **24 hours** |
| **Escalate** | 31+ days | Legal Escalation | Referred to Finance Manager | No automated email — human takes over |

> *Visual suggestion: Colour-gradient bar from green → yellow → orange → red → dark red*

---

## Slide 6 — Tech Stack & Why Local LLM

**Stack Choices and Rationale**

| Layer | Technology | Why |
|---|---|---|
| LLM | **Ollama + Mistral 7B** | Local, free, private, good JSON output |
| Agent Logic | Custom Python | Lightweight, transparent, no framework overhead |
| Data | pandas + CSV | Portable, editable by finance team in Excel |
| Validation | Pydantic v2 | Enforces strict output schema on every LLM call |
| Terminal UI | Rich | Professional colour-coded output without a frontend |
| Config | python-dotenv | Secrets managed securely, never hardcoded |

**Why not GPT-4 / Gemini?**

| Factor | Cloud LLM | Ollama / Mistral (chosen) |
|---|---|---|
| Cost | Per-token billing | **Free** |
| Privacy | Data sent to third party | **Stays on-machine** |
| Internet | Required | **Works offline** |
| Compliance | Data residency risk | **Zero risk** |

> *Visual suggestion: Side-by-side comparison card, Ollama logo*

---

## Slide 7 — Security Mitigations

**Built for a Finance Context — Security First**

| Risk | Mitigation |
|---|---|
| **Prompt Injection** | JSON-only system prompt + Pydantic validation gate |
| **PII / Data Privacy** | Fully local LLM — invoice data never leaves the machine |
| **API Key Exposure** | No external API keys; config via `.env` + `.gitignore` |
| **LLM Hallucination** | All fields injected from CSV; schema validation rejects bad output |
| **Unauthorised Access** | Local execution only; no exposed HTTP endpoint |
| **Email Spoofing** | `DRY_RUN=true` default; SPF/DKIM/DMARC recommended for prod |

**Compliance note:** The audit log (`output/audit_log.json`) captures every action with timestamps — suitable as an evidence trail for client dispute resolution.

---

## Slide 8 — Live Demo / Sample Output

**What the Terminal Looks Like**

```
╭──────────────────────────────────────────────────────────╮
│          💼  TCI Finance Credit Follow-Up Agent          │
│               Mode → DRY RUN: ON                        │
╰──────────────────────────────────────────────────────────╯

Found 10 overdue invoice(s). Processing…

Generating email for Kesari Tours Pvt Ltd (Invoice TCI-2026-1041)
— Stage 1, Warm & Friendly…

╭─ 📧 DRY RUN PREVIEW — TCI-2026-1041 ──────────────────────╮
│  Subject : Payment Reminder for Invoice TCI-2026-1041     │
│                                                           │
│  Dear Ramesh Nair,                                        │
│  We hope this email finds you well. We are writing to     │
│  kindly remind you about the pending payment of ₹87,500…  │
╰───────────────────────────────────────────────────────────╯

╭─ LEGAL ESCALATION ─────────────────────────────────────────╮
│  ⚠️  ESCALATION FLAGGED                                    │
│  Invoice : TCI-2026-0981  |  Client : Ezeego1 Travels      │
│  Days Overdue : 35 days   |  Action : Finance Manager      │
╰───────────────────────────────────────────────────────────╯

  ✅  Agent Run Complete
  Emails Queued (Dry Run)    : 8
  Escalated to Legal Review  : 2
  Failed                     : 0
```

> *Visual suggestion: Actual terminal screenshot from your machine — paste it here*

---

## Slide 9 — Results & Business Impact

**What This Delivers for TCI's Finance Team**

| Metric | Before (Manual) | After (Agent) |
|---|---|---|
| Time per follow-up batch | 2–3 hours/week | ~5 minutes setup + unattended run |
| Tone consistency | Varies by staff | 100% consistent per stage |
| Escalation coverage | Ad hoc | Automatic — 31+ days always flagged |
| Audit trail | Email threads / spreadsheets | Structured JSON per run |
| DSO impact (estimate) | Baseline | Potential 3–7 day DSO reduction with consistent follow-up |

**Key gains:**
- **Hours saved:** ~100+ hours/year for a 50-client portfolio
- **Consistency:** Every client gets the right tone at the right time — no missed invoices
- **Compliance:** Full audit log with timestamps for every action
- **Cost:** ₹0 LLM cost — fully local and free to run indefinitely

---

## Slide 10 — Learnings & Next Steps

**What I Learned**

- Designing prompts for **structured JSON output** from a local LLM requires iterating on the system prompt — strict rules and a Pydantic validation gate are essential
- Keeping modules **single-responsibility** makes testing and swapping components (e.g., LLM, data source) trivial
- **Rich** makes terminal-based agent output genuinely presentable for demos without needing a web frontend
- Local LLMs are **production-viable** for constrained, well-defined tasks like document drafting

**Next Steps**

| Priority | Enhancement |
|---|---|
| 🔴 High | **SMTP / SendGrid integration** — swap `DRY_RUN=false` path to actually send emails |
| 🔴 High | **Streamlit dashboard** — upload CSV, preview emails, one-click approve & send |
| 🟡 Medium | **Excel / ERP connector** — replace CSV with direct ERP API pull (SAP, Tally, Zoho) |
| 🟡 Medium | **Cloud LLM option** — add `LLM_PROVIDER` env var to toggle between Ollama and OpenAI/Gemini |
| 🟢 Low | **WhatsApp / SMS fallback** — for clients who don't respond to email |
| 🟢 Low | **Scheduling** — cron job or Airflow DAG to run the agent automatically every morning |

> *"The foundation is production-ready. The next sprint is about delivery channels and a UI."*
