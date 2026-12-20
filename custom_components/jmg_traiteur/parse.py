"""Lecture des pages du site de commande JMG Traiteur (sans dépendance à Home Assistant)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
import hashlib
import re

from bs4 import BeautifulSoup

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

RE_PAIEMENT = re.compile(r"(\d+)\s*livraisons?\s+dues?\s+pour\s+un\s+total\s+de\s*([\d\s.,]+?)\s*€", re.I)
RE_CALORIES = re.compile(r"(\d+)\s*(?:k?cal)?\.?$", re.I)
RE_DATE = re.compile(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?")


def hash_mot_de_passe(mot_de_passe: str) -> str:
    """Champ caché « mot_de_passe » : le site envoie le MD5 du mot de passe en majuscules."""
    return hashlib.md5(mot_de_passe.upper().encode("utf-8")).hexdigest()


def date_fr(jour: date) -> str:
    return f"{JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]} {jour.year}"


@dataclass
class Semaine:
    numero: int
    dates: str
    menu_id: str


@dataclass
class Accueil:
    id_cli: str | None
    repas_a_payer: int = 0
    montant_a_payer: float = 0.0
    semaines: list[Semaine] = field(default_factory=list)


@dataclass
class Jour:
    plats: list[str] = field(default_factory=list)
    calories: int = 0

    @property
    def commande(self) -> bool:
        return bool(self.plats)

    def as_dict(self, jour: date) -> dict:
        return {
            "date": date_fr(jour),
            "commande": self.commande,
            "plats": list(self.plats),
            "calories": self.calories,
        }


def parse_accueil(html: str) -> Accueil:
    """Page reçue après la connexion : identifiant client, montant dû et semaines."""
    soup = BeautifulSoup(html, "html.parser")
    champ = soup.find("input", {"name": "id-cli"})
    if not champ or not champ.get("value"):
        return Accueil(id_cli=None)
    accueil = Accueil(id_cli=champ["value"])

    texte = re.sub(r"\s+", " ", soup.get_text(" "))
    if m := RE_PAIEMENT.search(texte):
        accueil.repas_a_payer = int(m.group(1))
        montant = m.group(2).replace(" ", "").replace(",", ".")
        try:
            accueil.montant_a_payer = float(montant)
        except ValueError:
            pass

    table = soup.find("table", class_="choix-menu")
    if table:
        for row in table.find_all("tr"):
            bouton = row.select_one("button.menu.M")
            cells = row.find_all("td")
            if not bouton or len(cells) < 2 or not bouton.get("name"):
                continue
            num = re.search(r"\d+", cells[0].get_text(strip=True))
            if not num:
                continue
            accueil.semaines.append(
                Semaine(int(num.group()), cells[1].get_text(" ", strip=True), bouton["name"])
            )
    return accueil


def lundi_de_la_semaine(semaine: Semaine, aujourdhui: date) -> date:
    """Lundi de la semaine proposée.

    On lit d'abord la première date affichée (ex. « du 28/12 au 01/01 »), sinon on
    prend la semaine ISO de l'année la plus proche d'aujourd'hui (gère le passage
    d'année, que l'ancienne app calculait avec l'année en cours).
    """
    if m := RE_DATE.search(semaine.dates):
        jour, mois, annee = int(m.group(1)), int(m.group(2)), m.group(3)
        candidats = [int(annee) + (2000 if len(annee) == 2 else 0)] if annee else [
            aujourdhui.year - 1, aujourdhui.year, aujourdhui.year + 1
        ]
        dates = []
        for a in candidats:
            try:
                dates.append(date(a, mois, jour))
            except ValueError:
                continue
        if dates:
            d = min(dates, key=lambda d: abs((d - aujourdhui).days))
            return d - timedelta(days=d.weekday())

    dates = []
    for a in (aujourdhui.year - 1, aujourdhui.year, aujourdhui.year + 1):
        try:
            dates.append(date.fromisocalendar(a, semaine.numero, 1))
        except ValueError:
            continue
    if not dates:
        raise ValueError(f"Semaine {semaine.numero} invalide")
    return min(dates, key=lambda d: abs((d - aujourdhui).days))


def _nettoie_plat(texte: str) -> tuple[str, int]:
    plat = re.sub(r"\s+", " ", texte).strip()
    calories = 0
    if m := RE_CALORIES.search(plat):
        calories = int(m.group(1))
        plat = plat[: m.start()].strip()
    plat = re.split(r"calories", plat, flags=re.I)[0].strip(" :-–")
    return plat, calories


def parse_menu(html: str, lundi: date) -> dict[date, Jour]:
    """Tableau d'une semaine : pour chaque jour, les plats cochés (commandés)."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("#SaisieMenu > table") or soup.select_one("#SaisieMenu table")
    if not table:
        raise ValueError("Tableau de menu introuvable")
    lignes = table.find_all("tr")
    nb_jours = len(lignes[0].find_all("th", class_="menu-titre")) if lignes else 0
    if not nb_jours:
        raise ValueError("Aucun jour dans le tableau de menu")

    jours = [lundi + timedelta(days=i) for i in range(nb_jours)]
    menus = {j: Jour() for j in jours}
    for row in lignes[1:]:
        cells = row.find_all("td", recursive=False) or row.find_all("td")
        if len(cells) != 2 * nb_jours:
            continue
        for i, jour in enumerate(jours):
            case = cells[2 * i].find("input", {"type": "checkbox"})
            if not case or not case.has_attr("checked"):
                continue
            plat, calories = _nettoie_plat(cells[2 * i + 1].get_text(" ", strip=True))
            if plat:
                menus[jour].plats.append(plat)
            menus[jour].calories += calories
    return menus
