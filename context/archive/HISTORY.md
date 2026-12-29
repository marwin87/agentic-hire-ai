# Historia zmian

Streszczenie 23 zarchiwizowanych zmian, na podstawie ich `change.md` i planów. Opisuje to, co dana zmiana zakładała w swoim czasie. Pełne dokumenty są w `archive.tar.gz`, w folderach o nazwach z nagłówków:

```bash
tar -xzf context/archive/archive.tar.gz -C <katalog> 2026-05-25-fastapi-scaffold
```

## 2026-05-25: fundamenty

### 2026-05-25-fastapi-scaffold (F-01)
FastAPI jako warstwa aplikacji, agenci przerobieni na async, pierwsze endpointy (`/search_jobs`, `/validate_jobs`) zamiast wywołań z CLI i Streamlit.

### 2026-05-25-postgresql-pgvector-setup (F-02)
PostgreSQL z pgvector w Dockerze, modele ORM, migracje Alembic i warstwa repozytoriów.

### 2026-05-25-jwt-auth-middleware (F-03)
JWT i bcrypt. Token dostępu na 24 h plus refresh token. Świadomie bez unieważniania tokenów po stronie serwera, resetu hasła i weryfikacji e-maila.

### 2026-05-25-cv-vision-to-pgvector (F-04)
CV: PDF → Vision LLM → embeddingi w pgvector zamiast ChromaDB. Pełne przejście bez fallbacku, błąd ma być głośny. Fragmenty po 700 znaków.

### 2026-05-25-user-signup-auth (S-01, obejmuje S-02)
Rejestracja i logowanie z odświeżaniem tokenu, sesja przetrwa przeładowanie strony.

### 2026-05-25-user-cv-upload (S-03)
Upload CV (PDF do 10 MB). Pliki na dysku w `data/cv/`, metadane w bazie. Jedno aktywne CV na użytkownika.

### 2026-05-25-scout-api-endpoint (S-04)
Endpoint Scouta z JWT, kontekstem CV i zapisem ofert per użytkownik. *Endpoint i agentowy Scout usunięte 2026-12-29.*

## 2026-05-26 do 05-29: przepływ, UI, scraping

### 2026-05-26-validate-jobs-endpoint (S-05)
Synchroniczna walidacja ofert: URL, HTTP i wygaśnięcie, z powodem odrzucenia dla każdej. *Walidator LLM usunięty 2026-12-29.*

### 2026-05-26-orchestrator-api-endpoint (S-09)
Osobny `/api/orchestrate` do oceny i opinii. *Zbudowany i następnego dnia zastąpiony przez wspólny workflow.*

### 2026-05-27-graph-workflow-api (S-06)
LangGraph jako główny orkiestrator: `/api/workflows/search-jobs` spina cały przepływ. Błąd jednej oferty nie blokuje pozostałych. Zastąpił osobne endpointy agentów.

### 2026-05-27-tailor-api-endpoint (S-07)
Zamknięte bez implementacji, Tailor jest ostatnim krokiem wspólnego workflow.

### 2026-05-27-user-job-list (S-08)
`GET /api/jobs` ze stronicowaniem, od najnowszych, z oceną dopasowania, tylko własne oferty.

### 2026-05-28-docker-compose-hardening (F-05)
Utwardzenie Docker Compose: rotacja logów, limity CPU, walidacja konfiguracji przy starcie, mniej wystawionych portów, usunięta ChromaDB.

### 2026-05-28-ui-replacement (F-06)
Next.js 15 zamiast Streamlit i statycznego HTML. JWT w ciasteczkach httpOnly, postęp agentów przez SSE (bez WebSocketów).

### 2026-05-29-scout-scraping-upgrade (S-10)
Playwright i JSON-LD zamiast BeautifulSoup, rozpoznawanie stron z listami ofert. *Zastąpione 2026-12-29 przez adaptery portali.*

## 2026-06: zapis wyników i testy

### 2026-06-01-evaluation-persistence (S-11)
Ocena, uzasadnienie i opinia Tailora zapisywane (upsert) do tabeli `evaluations`, dla ofert z listy polecanych.

### 2026-06-01-testing-data-integrity (test-plan, faza 1)
Pierwsze testy integracyjne na prawdziwym PostgreSQL. Naprawione trzy luki w izolacji `user_id` w repozytoriach.

### 2026-06-03-e2e-auth-isolation (S-12)
Test w przeglądarce: użytkownik B nie widzi ofert ani CV użytkownika A. Dane zasiewane przez endpointy dostępne tylko w trybie debug.

### 2026-06-05-testing-agent-logic-regression (test-plan, faza 2)
Testy walidatora, pętli ponownego wyszukiwania i trafności RAG (właściwy fragment CV wygrywa z mylącym). *Testy walidatora LLM i pętli usunięte razem z kodem 2026-12-29.*

### 2026-06-05-testing-streaming-resilience (test-plan, faza 3)
Test: po rozłączeniu klienta SSE nie powstaje osierocony zapis oceny w bazie.

### 2026-06-05-testing-security-gate (test-plan, faza 4)
Surowe wyjątki usunięte z odpowiedzi API, klucz OpenRouter, sekret JWT i adres bazy jako `SecretStr`, testy pilnujące wycieków.

## 2026-07 do 12

### 2026-07-09-docx-cv-upload-support (S-13)
CV także w `.docx`, tekst czytany przez `python-docx`, bez Vision i bez programów biurowych. `.doc` nieobsługiwany.

### 2026-12-29-scout-portal-adapters (S-14)
Agentowego Scouta zmyślającego opisy zastąpiły adaptery pracuj.pl, NoFluffJobs i JustJoin czytające `JobPosting`. Usunięte: OrioSearch, walidator LLM, parser i pętla ponownego wyszukiwania. LinkedIn pominięty. Werdykt Tailora wynika z oceny. Diagnoza w `context/foundation/scout-audit.md`.
