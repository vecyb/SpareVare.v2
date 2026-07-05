# Dagligvare-app - handlekurv basert på tilbudsaviser (MVP uten innlogging)

MVP som lar deg søke opp varer, legge dem i en handlekurv, og se hvilken
butikk (eller kombinasjon av butikker) som gir lavest pris basert på
varer som faktisk er på tilbud i opplastede tilbudsaviser.

Denne versjonen har **ingen innlogging**. Opplastingssiden er åpen for
alle som har lenken til appen, med vilje - målet nå er å validere at
opplasting, tolkning og bruk av dataene fungerer godt, før du bruker tid
på brukerhåndtering. Se "Videre arbeid" nederst for hvordan du strammer
inn tilgangen senere.

Appen viser IKKE full handlekurv-totalpris for hele sortimentet - kun
tilbudsvarer. Det er en bevisst forenkling for å komme raskt i gang.

## Struktur

```
app.py                        Hovedside - handlekurv
pages/1_Tilbudsaviser.py      Se opplastede aviser
pages/2_Last_opp_avis.py      Last opp PDF, tolk med Claude, godkjenn og lagre
utils/db.py                   All kommunikasjon med Supabase
utils/extraction.py           PDF -> bilder -> Claude vision -> tilbudsliste
utils/cart.py                 Beregning: billigste butikk / billigst kombinert
supabase_schema.sql           Databaseskjema, kjøres i Supabase
requirements.txt
.streamlit/secrets_example.toml   Mal for secrets (kopier og fyll inn selv)
```

---

## 1. Opprett Supabase-prosjekt

1. Gå til https://supabase.com, logg inn, og opprett et nytt prosjekt.
2. Gå til **SQL Editor** i venstremenyen, lim inn hele innholdet i
   `supabase_schema.sql`, og kjør det. Dette oppretter alle tabeller,
   indekser, RLS-policyer (åpne for lesing og skriving), og seeder noen
   eksempel-butikker og product_tags.
3. Gå til **Storage** i venstremenyen og opprett en bucket med navn
   `flyers`. Sett den til **public** (enklest for MVP).
4. Gå til **Project Settings -> API**. Der finner du:
   - `Project URL` -> dette er `SUPABASE_URL`
   - `anon public` key -> dette er `SUPABASE_ANON_KEY`

Det er alt du trenger fra Supabase for denne versjonen - ingen
service_role-nøkkel eller brukertabeller.

---

## 2. Anthropic API-nøkkel (for PDF-tolkning)

1. Gå til https://console.anthropic.com, opprett en API-nøkkel.
2. Denne brukes av `utils/extraction.py` til å lese ut varer/priser fra
   avis-sidene. Vær obs på at dette har en liten kostnad per side som
   tolkes (typisk noen få øre til noen kroner per side, avhengig av
   modell og oppløsning) - dette er ikke gratis, men billig i denne skalaen.

---

## 3. Legg koden på GitHub

Kjør fra rotmappen til prosjektet (der `app.py` ligger):

```bash
git init
git add .
git commit -m "Første versjon av dagligvare-appen (uten innlogging)"
```

Opprett et nytt, tomt repo på https://github.com/new (ikke initialiser
med README der, siden du allerede har innhold lokalt). Koble og push:

```bash
git branch -M main
git remote add origin https://github.com/DITT-BRUKERNAVN/DITT-REPO-NAVN.git
git push -u origin main
```

`.streamlit/secrets.toml` (med reelle hemmeligheter) skal IKKE committes.
Den ligger allerede i `.gitignore`. Kun `.streamlit/secrets_example.toml`
(uten reelle verdier) skal være i Git.

---

## 4. Deploy til Streamlit Community Cloud

1. Gå til https://share.streamlit.io og logg inn med GitHub-kontoen din.
2. Klikk **New app**, velg repoet og branchen (`main`), og sett
   **Main file path** til `app.py`.
3. Før du trykker Deploy, gå til **Advanced settings -> Secrets**, og lim
   inn innholdet fra `.streamlit/secrets_example.toml`, men med dine
   ekte verdier for `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
   `ANTHROPIC_API_KEY` og `FLYER_BUCKET`.
4. Trykk **Deploy**.

Når du senere pusher nye commits til `main` på GitHub, redeployer
Streamlit Cloud automatisk.

### Lokal utvikling (valgfritt, men nyttig før du pusher)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .streamlit/secrets_example.toml .streamlit/secrets.toml
# rediger .streamlit/secrets.toml med dine ekte verdier

streamlit run app.py
```

---

## 5. Bruk

- **Last opp avis** (`Last opp avis`-siden i menyen): velg butikk, gyldighetsperiode,
  last opp PDF-en. Claude tolker hver side og foreslår varenavn, pris og
  kategori-tag. Du får opp en redigerbar tabell - rett det som er feil,
  fyll inn/juster kategori-tag der det trengs, og trykk "Lagre godkjente
  varer". Da blir avisen synlig i `Tilbudsaviser`, og varene dukker opp
  i søket på handlekurv-siden.
- **Handlekurv** (hovedsiden): søk opp varer via de forhåndsdefinerte
  tagsene, legg dem i kurven, og velg "Billigste butikk totalt" eller
  "Billigst kombinert".

---

## Videre arbeid (naturlige neste steg)

- **Innlogging for opplasting**: når du er klar for det, er den enkleste
  veien å legge en `admin_users`-tabell tilbake (med bcrypt-hashet
  passord) og en enkel innloggingssjekk foran `2_Last_opp_avis.py`, og
  samtidig stramme inn RLS-policyene i `supabase_schema.sql` slik at
  kun en beskyttet service_role-nøkkel kan skrive (ikke anon-nøkkelen,
  som ligger åpent i appen din). Spør meg gjerne når du vil ha dette -
  det er en liten endring å legge til i etterkant.
- **Kunde-innlogging**: Supabase Auth (e-post/passord eller Google/Vipps
  login) kan legges til når du vil lagre handlelister per bruker,
  favoritter, eller sende prisvarsler.
- **Full handlekurv-totalpris**: hent inn ordinærpriser via f.eks
  Kassalapp sitt API og legg dem i en egen `regular_prices`-tabell, og
  utvid beregningen i `utils/cart.py` til å falle tilbake på ordinærpris
  når det ikke finnes noe tilbud.
