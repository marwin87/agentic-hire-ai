# Audyt Scout Agenta (2026-12-29)

## Werdykt

Scout nie jest „słaby” przez prompt ani model. Ma zepsute wejście, a gdy nie dostaje danych, **zmyśla**.
Zalecenie: nie łatać pętli agentowej, tylko zastąpić ją deterministycznym pobieraniem ofert, a LLM zostawić do rozumienia kryteriów i oceny dopasowania.

## Jak sprawdzałem

Zapytania do lokalnego OrioSearch i SearXNG, prawdziwe `scrape_webpage_tool` i `JobValidator`, jeden pełny przebieg `ScoutAgent` (kryteria: „Senior Python Developer, remote, Poland”, sztuczne CV, z adresem OrioSearch nadpisanym na port 8000) i prototyp bez LLM. Jeden przebieg i jedno kryterium: to diagnoza, nie benchmark. Kodu aplikacji nie zmieniałem.

## Przyczyny źródłowe (potwierdzone uruchomieniem)

### 1. Model wymyśla treść ofert (najgroźniejsze)

Przebieg zwrócił 4 oferty z NoFluffJobs z opisami po 376–568 znaków. Dla **żadnej** scraper nie oddał treści:

- NoFluffJobs trzyma `JobPosting` w `@graph`, a `_JSON_LD_JS` (`backend/src/tools/scrape.py:36`) tego nie obsługuje,
- strona oferty ma linki do podobnych ofert, więc zostaje uznana za listę i zwraca `JOB_LINKS:`,
- prompt każe podać „FULL Description”, więc model dopisał je sam (jednej z 4 stron w ogóle nie otworzył).

Prawdziwe opisy mają 1361–3205 znaków. Orchestrator ocenia więc dopasowanie do tekstu, którego nie ma w ogłoszeniu, a Tailor go komentuje.

### 2. Wyszukiwarka zwraca zero wyników

- OrioSearch: 0 wyników na 5/5 zapytań. SearXNG: Brave „too many requests”, DuckDuckGo i Startpage CAPTCHA.
- API odpowiada 200 z pustą listą, a `/api/search/status` sprawdza tylko, czy serwer odpowiada. UI pokazuje, że wszystko działa.
- Lokalne `.env` wskazuje `host.docker.internal:8003`, a kontener słucha na **8000**. Docker Compose nadpisuje to poprawnym portem, uruchomienie lokalne nie.

To stan z chwili testu. Blokady są czasowe, ale wracają, bo to scraping publicznych wyszukiwarek z jednego IP (moje zapytania testowe mogły je przedłużyć).

### 3. pracuj.pl: wszystkie oferty mogą odpadać w walidacji

`JobValidator` pobiera stronę przez `httpx`, Cloudflare odpowiada 403, oferta dostaje `HTTP_ERROR`. Potwierdzone na żywej ofercie. Playwright tę samą stronę otwiera.

## Pozostałe problemy (z lektury kodu)

| Problem | Gdzie | Skutek |
|---|---|---|
| Każdy rescout waliduje od nowa całe `found_jobs` | `graph.py`, `validate_and_limit_jobs_node` | odrzucone oferty dublują się w `rejected_jobs` |
| Pusty pierwszy przebieg kończy workflow | `graph.py`, `should_rescout` | brak ponowienia wtedy, gdy jest potrzebne |
| Parser czyta streszczenie modelu, nie dane ze strony | `scout.py`, `_parse_answers` | stratne przepisywanie i kolejne miejsce na halucynacje |
| Listing = „3+ linki z `job`/`offer` w ścieżce” | `scrape.py` | kategorie justjoin i strony SEO LinkedIn jako „oferty” |
| `validThrough` z JSON-LD nieużywane, wygaśnięcie ocenia `gpt-4o` | `job_validator.py` | koszt i niepewność zamiast porównania dat |
| Wyniki wyszukiwania jako `str(dict)`, błędy jako zwykły tekst | `search.py` | model nie odróżnia awarii od braku ofert |
| `except Exception` wokół wywołań zewnętrznych | `scout.py` | sprzeczne z `lessons.md`, awarie znikają w logach |
| Testy w całości na mockach | `backend/tests/` | żaden z trzech problemów wyżej nie mógł ich wywrócić |

## Zmierzone porównanie

| | Obecny Scout | Prototyp: GET listy → GET ofert → JSON-LD |
|---|---|---|
| Oferty | 4 | 20 (limit prototypu: 10 na portal) |
| Prawdziwy opis | 0 z 4 | 20 z 20 |
| Czas | 75 s | 3,4 s |
| Wywołania LLM | 9 (26,8k in / 2,3k out, ok. 0,02 USD) | 0 |

Prototyp obejmował JustJoin i NoFluffJobs (pracuj.pl zablokował `httpx`), brał stałą kategorię „python” i nie filtrował po seniority ani trybie pracy. Mediana opisu: JustJoin 3359 znaków, NoFluffJobs 1040. Przed wdrożeniem trzeba sprawdzić, czy JSON-LD NoFluffJobs zawiera listę wymagań.

## Zależności

**OrioSearch: usunąć.** Trzy kontenery i osobne repo po to, by scrapować wyszukiwarki, które to blokują. Do ofert z portali wyszukiwarka nie jest potrzebna. Jeśli ma zostać odkrywanie poza portalami (strony karier), lepiej zwykłe płatne API:

- [Brave Search API](https://brave.com/search/api/): ok. 5 USD darmowego kredytu miesięcznie (ok. 1000 zapytań), wymaga karty ([opis](https://cloro.dev/comparisons/brave-search-api-alternatives/)),
- Tavily: ok. 1000 darmowych kredytów miesięcznie; Exa: kredyt miesięczny ([porównanie](https://wetheflywheel.com/en/guides/free-search-apis-for-ai-agents/)),
- [OpenRouter web search](https://openrouter.ai/docs/guides/features/server-tools/web-search): ten sam klucz, który już masz, płatne za zapytanie i wyniki.

Ceny pochodzą głównie ze źródeł trzecich; sprawdź cennik dostawcy przed wyborem.

**Playwright: niepotrzebny dla JustJoin i NoFluffJobs.** Potrzebny tylko dla pracuj.pl. Albo rezygnujesz z pracuj.pl i usuwasz Playwright z Chromium z obrazu, albo zostaje jako fallback dla tego jednego źródła.

**Dostęp i zasady.** JustJoin i NoFluffJobs mają `Disallow: /api/` w `robots.txt`, więc ich wewnętrznych API nie polecam (odpytałem je testowo, działają). Strony list i ofert nie są tam zablokowane, ale regulaminy portali warto przeczytać przed publicznym udostępnieniem aplikacji. LinkedIn zabrania automatycznego pobierania: usunąłbym go z domyślnych portali.

## Docelowa architektura

```
kryteria + CV ──LLM (1 wywołanie, structured output)──▶ {technologia, seniority, tryb, miasto}
     ▼
adaptery źródeł (kod): URL listy → linki → oferty → JSON-LD → JobOffer
     ▼
filtr (kod): duplikaty, validThrough, już widziane
     ▼
Orchestrator (bez zmian) → Tailor
```

Znika: pętla narzędziowa, `JobParser`, fallback search, pre-seeding, węzeł LLM-walidacji, rescout (zastępuje go paginacja). Kompromis: nowe źródło to nowy mały adapter, a zmiana HTML portalu może go zepsuć. Dlatego każdy adapter powinien zgłaszać błąd, gdy zwraca 0 ofert.

## Plan

**Etap 0, szybkie naprawy**
1. Port w `.env` na 8000.
2. Obsługa `@graph` w `_JSON_LD_JS` i JSON-LD przed wykrywaniem listy.
3. Twarda bramka: oferta przechodzi tylko, jeśli jej URL został zescrapowany z treścią; opis bierzemy z narzędzia, nie od modelu.
4. „0 wyników” z wyszukiwarki to błąd widoczny w UI.

**Etap 1:** deterministyczny Scout dla JustJoin i NoFluffJobs, z testem na zapisanym HTML.

**Etap 2:** walidacja po statusie HTTP i `validThrough`, usunięcie OrioSearch i pętli rescout.

**Etap 3:** mały zestaw ewaluacyjny (kilkanaście par kryteria/CV z ręczną oceną). Dopiero na nim wybierać modele i decydować, czy potrzebne jest API wyszukiwania. Obecne modele nie są przyczyną problemów.

Jeśli idziesz od razu w Etap 1, z Etapu 0 rób tylko punkty 1 i 2; punkt 3 wynika z nowej architektury.
