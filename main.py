"""
Autor: Eva Nováková
Projekt: elections_scraper
Popis: Tichý a rychlý scraper výsledků voleb z webu volby.cz.
"""

import sys
import requests
from bs4 import BeautifulSoup
import csv

def get_html(url):
    """Stáhne HTML zadané stránky."""
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        print(f"Chyba při stahování stránky: {e}")
        sys.exit(1)

def parse_main_page(html):
    """Vrátí seznam obcí s jejich kódy a odkazy na detailní stránky."""
    soup = BeautifulSoup(html, "html.parser")
    municipalities = []

    table = soup.find("table")
    if not table:
        print("Chybný odkaz! Stránka neobsahuje žádnou tabulku s obcemi.")
        sys.exit(1)

    rows = table.find_all("tr")[1:]  # přeskočí hlavičku
    for row in rows:
        cells = row.find_all("td")
        if len(cells) >= 2:
            link_tag = cells[1].find("a") or cells[-1].find("a")
            if link_tag and "href" in link_tag.attrs:
                code = cells[0].text.strip()
                name = cells[1].text.strip()
                link = link_tag["href"]
                if not link.startswith("http"):
                    link = "https://www.volby.cz/pls/ps2017nss/" + link
                municipalities.append({"code": code, "name": name, "link": link})

    if not municipalities:
        print("Stránka neobsahuje žádné obce.")
        sys.exit(1)

    print(f"Nalezeno obcí: {len(municipalities)}")
    return municipalities

def parse_detail_page(url):
    """Vrátí výsledky hlasování pro danou obec."""
    html = get_html(url)
    soup = BeautifulSoup(html, "html.parser")

    def safe_get_cell(header):
        """Bezpečně vrátí text z buňky <td headers=...> nebo '0'."""
        cell = soup.find("td", {"headers": header})
        return cell.text.replace("\xa0", "") if cell else "0"

    voters = safe_get_cell("sa2")
    envelopes = safe_get_cell("sa3")
    valid_votes = safe_get_cell("sa6")

    parties = {}
    for table in soup.find_all("table"):
        cls = table.get("class")
        if cls and any(c.startswith("t2") for c in cls):
            rows = table.find_all("tr")[2:]  # přeskočí hlavičku
            for row in rows:
                cells = row.find_all("td")
                if len(cells) >= 3:
                    party = cells[1].text.strip()
                    votes = cells[2].text.strip().replace("\xa0", "")
                    parties[party] = votes

    return {"voters": voters, "envelopes": envelopes, "valid_votes": valid_votes, "parties": parties}

def save_to_csv(filename, municipalities):
    """Uloží všechna data do CSV."""
    all_parties = set()
    for m in municipalities:
        all_parties.update(m["results"]["parties"].keys())
    all_parties = sorted(all_parties)

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        header = ["kód", "název_obce", "voliči", "obálky", "platné_hlasy"] + all_parties
        writer.writerow(header)

        for m in municipalities:
            row = [
                m["code"],
                m["name"],
                m["results"]["voters"],
                m["results"]["envelopes"],
                m["results"]["valid_votes"]
            ]
            for party in all_parties:
                row.append(m["results"]["parties"].get(party, "0"))
            writer.writerow(row)

def main():
    print("=== SPUŠTĚNA TICHÁ A RYCHLÁ VERZE SCRAPERU ===")

    if len(sys.argv) != 3:
        print("Použití: python main.py <URL> <výstupní_soubor.csv>")
        sys.exit(1)

    url = sys.argv[1]
    output_file = sys.argv[2]

    if not url.startswith("https://www.volby.cz"):
        print("Chybný odkaz! Zadejte platné URL ze stránky volby.cz.")
        sys.exit(1)

    html = get_html(url)
    municipalities = parse_main_page(html)

    # Stahování bez výpisu
    for m in municipalities:
        try:
            m["results"] = parse_detail_page(m["link"])
        except Exception:
            m["results"] = {"voters": "0", "envelopes": "0", "valid_votes": "0", "parties": {}}

    save_to_csv(output_file, municipalities)
    print(f"Hotovo! Data byla uložena do {output_file}")

if __name__ == "__main__":
    main()