# Spec: Scout na adapterach portali

## Cel

Użytkownik podaje CV i kryteria, dostaje aktualne oferty z pracuj.pl, NoFluffJobs i JustJoin z prawdziwym opisem i oceną dopasowania.

**Zasada nadrzędna:** tytuł, firma i opis oferty pochodzą dosłownie ze strony. LLM ich nie pisze.

## Graf

LangGraph zostaje, nazwy węzłów bez zmian.

```
scout ──(są oferty)──▶ validate_jobs ──▶ orchestrator ──▶ tailor
  └──(brak)──▶ koniec, z informacją dlaczego
```

- **scout:** 1 wywołanie LLM zamienia kryteria i CV na `SearchQuery(keyword, seniority, remote, city)`, potem równolegle uruchamia adaptery.
- **validate_jobs:** bez LLM. Usuwa duplikaty (URL oraz para tytuł + firma, bo NoFluffJobs powtarza ofertę per region), oferty po `validThrough` i bez opisu, stosuje filtry remote/seniority, gdy strona podaje te dane. Brak danych nie odrzuca.
- **orchestrator, tailor:** bez zmian.
- Pętla rescout znika.

## Adaptery

Jeden moduł `backend/src/tools/portals.py`: trzy wpisy (nazwa, budowa URL listy, wzorzec linku, sposób pobrania) i wspólny parser JSON-LD (obsługuje obiekt, listę i `@graph`). Bez klas per portal.

| Portal | Pobranie | URL listy |
|---|---|---|
| justjoin.it | `httpx` | `/job-offers/{miasto \| remote \| all-locations}/{keyword}` |
| nofluffjobs.com | `httpx` | `/pl/{keyword}`, `/pl/praca-zdalna/{keyword}`, `/pl/{miasto}/{keyword}` |
| pracuj.pl | Playwright | `/praca/{keyword};kw` |

- Do opisu dołączamy pole `skills` (NoFluffJobs trzyma tam wymagania).
- Wynagrodzenie: obsługa zakresu i pojedynczej wartości.
- Limit: do `max_valid_offers` (10) po filtrach, brane po kolei z portali, żeby jeden nie zajął całej puli.
- Konfiguracja `preferred_job_portals` staje się listą włączonych adapterów.

**Do sprawdzenia na początku implementacji:** `keyword` spoza IT i wielowyrazowy, filtry pracuj.pl, filtr seniority w adresach, paginacja. Sprawdzony jest głównie przypadek „python”.

## Błędy

- Adapter, który dostał błąd HTTP albo znalazł 0 linków, zgłasza to w logu aktywności z nazwą portalu. Pozostałe działają dalej.
- Gdy zawiodą wszystkie, wynik to błąd, a nie „nie znaleziono ofert”.
- Łapiemy tylko wyjątki HTTP, Playwright i parsowania (zgodnie z `lessons.md`).
- Nie dodajemy technik omijania zabezpieczeń. Jeśli Cloudflare zacznie blokować przeglądarkę, pracuj.pl zgłasza błąd.

## Usuwane

- pętla narzędziowa Scouta, pre-seeding, fallback search,
- `search.py` (OrioSearch), `job_parser.py`, `job_validator.py`, sentinel `JOB_LINKS:`,
- `/api/search/status` z banerem w UI, licznik rund,
- ustawienia OrioSearch, `max_scout_runs`, `scout_max_iterations`, walidatora i parsera (też w `.env.example`, `docker-compose.yml`, README),
- `linkedin.com` z domyślnych portali.

Playwright zostaje, tylko dla pracuj.pl.

## Testy

- Parser i każdy adapter na zapisanych fragmentach HTML, z zamockowanym HTTP.
- Filtry, limit, częściowa i całkowita awaria.
- Aktualizacja testów grafu i Scouta.
- Ręczny skrypt sprawdzający żywe portale (poza CI).

## Kryteria sukcesu

1. Dla „Senior Python Developer, remote” są oferty z każdego z trzech portali, każda z niepustym opisem ze strony.
2. Awaria portalu jest widoczna w UI.
3. `pytest`, `mypy`, `ruff` i lint frontendu przechodzą.

## Poza zakresem

Wklejanie ofert, API wyszukiwania i szukanie poza trzema portalami, pamiętanie ofert widzianych w poprzednich wyszukiwaniach, zmiana modeli, zestaw ewaluacyjny (następny krok).
